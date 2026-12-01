#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M3 收尾：把 15 份新样本测成 results_m3.json（与主实验 results.json 分开存放，互不覆盖）。"""
import json
from pathlib import Path

from metrics import metrics

ROOT = Path(__file__).resolve().parent.parent
META = ROOT / "results" / "meta_m3.json"
OUT = ROOT / "results" / "results_m3.json"
MIN_CHARS = 300


def main():
    meta = json.loads(META.read_text(encoding="utf-8"))
    samples, missing = [], []
    for it in meta["items"]:
        p = ROOT / it["sample_file"]
        rec = {"id": it["id"], "scene": it["scene"], "arm": it["arm"], "rep": it["rep"],
               "prompt_file": it["prompt_file"], "sample_file": it["sample_file"]}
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
        samples.append(rec)

    OUT.write_text(json.dumps({"samples": samples, "missing": missing}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    ok = [s for s in samples if s["status"] == "ok"]
    print(f"样本 {len(samples)}：ok={len(ok)} failed={len(missing)}")
    for s in samples:
        tag = s.get("metrics", {}).get("chars", "—")
        print(f"  {s['id']:8s} {s['status']:6s} chars={tag}")


if __name__ == "__main__":
    main()
