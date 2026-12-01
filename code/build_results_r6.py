#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""收 R6 样本 → results/results_r6.json（n=6/格）。"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import metrics  # noqa: E402

SRC = ROOT / "results" / "samples_r6"
ARMS, SCENES, REPS = ("a", "b"), ("dialogue", "combat"), 6


def residue(text):
    return bool(re.search(r"^#|^\*\*|^```|^\s*[-*]\s+\*\*", text, re.M))


def quote_style(t):
    n = {"corner": t.count("“"), "jiao": t.count("「"), "ascii": t.count('"')}
    top = max(n, key=n.get)
    return top if n[top] else "none"


def main():
    samples, missing = [], []
    for arm in ARMS:
        for scene in SCENES:
            for r in range(1, REPS + 1):
                sid = f"{arm}-{scene}-r{r}"
                f = SRC / f"{sid}.md"
                if not f.exists():
                    missing.append(sid)
                    continue
                text = f.read_text(encoding="utf-8").strip()
                samples.append({"id": sid, "scene": scene, "arm": arm, "rep": r,
                                "prompt_file": f"results/prompts_r6/{sid}.txt",
                                "sample_file": f"results/samples_r6/{sid}.md",
                                "metrics": metrics(text), "status": "ok",
                                "md_residue": residue(text), "quote_style": quote_style(text),
                                "sha256_16": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
                                "mtime": f.stat().st_mtime_ns, "head": text[:100]})
    out = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "design": "R6：a'(基线+字数约束) vs b'(数值目标+字数约束)，2 场景 × 6 次",
           "n_requested": len(ARMS) * len(SCENES) * REPS, "n_ok": len(samples),
           "n_failed": len(missing), "failed_ids": missing, "samples": samples}
    (ROOT / "results" / "results_r6.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"收样 {len(samples)}/{len(ARMS)*len(SCENES)*REPS}；缺失 {missing}")
    print("markdown 残留:", [s["id"] for s in samples if s["md_residue"]] or "无")
    for scene in SCENES:
        for arm in ARMS:
            g = [s["metrics"] for s in samples if s["arm"] == arm and s["scene"] == scene]
            if not g:
                continue
            m = lambda k: sum(x[k] for x in g) / len(g)  # noqa: E731
            print(f"  {arm}/{scene:9s} n={len(g)} 字数 {m('chars'):6.0f} 句长 {m('mean_sent_len'):6.2f} "
                  f"≤12 {m('share_le12'):5.1f} 超1200 {sum(1 for x in g if x['chars']>1200)}")


if __name__ == "__main__":
    main()
