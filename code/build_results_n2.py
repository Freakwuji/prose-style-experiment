#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""收 N2 样本 → results/results_n2.json（含 md 残留检查与引号写法记录）。"""
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import metrics  # noqa: E402

SRC = ROOT / "results" / "samples_n2"
ARMS = ("a", "b", "c")
SCENES = ("dialogue", "combat")
REPS = 3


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
                m = metrics(text)
                samples.append({"id": sid, "scene": scene, "arm": arm, "rep": r,
                                "prompt_file": f"results/prompts_n2/{sid}.txt",
                                "sample_file": f"results/samples_n2/{sid}.md",
                                "metrics": m, "status": "ok",
                                "md_residue": residue(text), "quote_style": quote_style(text),
                                "head": text[:100]})
    out = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "design": "N2：a 基线 / b 定量目标（作者自身值）/ c 体裁内示范段；2 场景 × 3 次 = 18",
           "n_requested": len(ARMS) * len(SCENES) * REPS, "n_ok": len(samples),
           "n_failed": len(missing), "failed_ids": missing, "samples": samples}
    (ROOT / "results" / "results_n2.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"收样 {len(samples)}/{len(ARMS)*len(SCENES)*REPS}；缺失 {missing}")
    print("markdown 残留:", [s["id"] for s in samples if s["md_residue"]] or "无")
    for s in samples:
        m = s["metrics"]
        print(f"  {s['id']:18s} {m['chars']:5d}字 句长{m['mean_sent_len']:6.2f} "
              f"≤12 {m['share_le12']:5.1f} 引号(any){m['quote_any_per1k']:6.2f} "
              f"[{s['quote_style']}]")


if __name__ == "__main__":
    main()
