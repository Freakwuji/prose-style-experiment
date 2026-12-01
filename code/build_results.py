#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""S4 收尾：把 24 份样本测成 results.json（所有下游数字的唯一来源）。

规则：
- 样本文件缺失 / 空 / 少于 300 汉字 → status="failed"，保留原始文本片段，**不静默丢弃**
- markdown 残留如实记录（真实使用场景也会发生），不因此判失败
"""
import json
from pathlib import Path

from metrics import metrics

ROOT = Path(__file__).resolve().parent.parent
META = ROOT / "results" / "meta.json"
OUT = ROOT / "results" / "results.json"
MIN_CHARS = 300


def main():
    meta = json.loads(META.read_text(encoding="utf-8"))
    samples, missing = [], []
    for it in meta["items"]:
        p = ROOT / it["sample_file"]
        rec = {
            "id": it["id"], "scene": it["scene"], "arm": it["arm"], "rep": it["rep"],
            "prompt_file": it["prompt_file"], "sample_file": it["sample_file"],
        }
        if not p.exists():
            rec.update({"status": "failed", "error": "file missing"})
            missing.append(it["id"])
            samples.append(rec)
            continue
        txt = p.read_text(encoding="utf-8").strip()
        if not txt:
            rec.update({"status": "failed", "error": "empty file"})
            missing.append(it["id"])
            samples.append(rec)
            continue
        m = metrics(txt)
        rec["metrics"] = m
        rec["status"] = "ok" if m["chars"] >= MIN_CHARS else "failed"
        if rec["status"] == "failed":
            rec["error"] = f"too short ({m['chars']} chars)"
            missing.append(it["id"])
        # markdown 残留如实记录
        rec["md_residue"] = any(tok in txt for tok in ("**", "## ", "- ", "1. "))
        rec["head"] = txt[:60]
        samples.append(rec)

    ok = [s for s in samples if s["status"] == "ok"]
    payload = {
        "generated_at": "2026-11-27",
        "design": "4 arms x 2 scenes x 3 reps",
        "n_requested": len(meta["items"]),
        "n_ok": len(ok),
        "n_failed": len(samples) - len(ok),
        "failed_ids": missing,
        "samples": samples,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"样本 {len(samples)}：ok={len(ok)} failed={payload['n_failed']}")
    if missing:
        print("失败：", ", ".join(missing))
    for arm in "ABCD":
        for scene in ("dialogue", "combat"):
            rows = [s for s in ok if s["arm"] == arm and s["scene"] == scene]
            if not rows:
                continue
            ms = [r["metrics"]["mean_sent_len"] for r in rows]
            ds = [r["metrics"]["dash_per1k"] for r in rows]
            print(f"  {arm}/{scene:8s} n={len(rows)} 均句长={min(ms):.1f}–{max(ms):.1f} 破折号={min(ds):.1f}–{max(ds):.1f}")
    print(f"写入 {OUT}")


if __name__ == "__main__":
    main()
