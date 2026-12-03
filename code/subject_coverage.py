# -*- coding: utf-8 -*-
"""R283 覆盖度诊断：主语检测能覆盖多少句对？零主语合并的可操作空间有多大。

用法：python -X utf8 code/subject_coverage.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from cohesion import hz, split_sents    # noqa: E402
from subject_stats import head_subject  # noqa: E402


def cover(t: str) -> dict:
    ss = [s for s in split_sents(t) if hz(s)]
    heads = [head_subject(s) for s in ss]
    det = sum(1 for h in heads if h)
    pairs = sum(1 for i in range(1, len(heads)) if heads[i] and heads[i - 1])
    merg = 0
    for i in range(1, len(heads)):
        a, b = heads[i - 1], heads[i]
        if a and b and b != "PRON" and a == b:
            merg += 1
        elif a and b and b == "PRON" and a != "PRON":
            merg += 1
    return {"n_sent": len(ss), "detected": det / max(1, len(ss)),
            "pairs": pairs, "mergeable": merg}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    items = json.loads((ROOT / "results" / "judge_abs_inputs.json").read_text(encoding="utf-8"))["items"]
    rows = [{"queue": x["queue"], **cover(x["text"])} for x in items]
    print("== R283 主语检测覆盖度（12 人写 / 12 机器）")
    out = {}
    for q in ("human", "machine"):
        sub = [r for r in rows if r["queue"] == q]
        print("   %-8s 句数 %.1f｜可检测主语占比 %.2f｜可判定句对 %.1f｜可零主语合并 %.1f"
              % (q, st.mean([r["n_sent"] for r in sub]), st.mean([r["detected"] for r in sub]),
                 st.mean([r["pairs"] for r in sub]), st.mean([r["mergeable"] for r in sub])))
        out[q] = {k: round(st.mean([r[k] for r in sub]), 3)
                  for k in ("n_sent", "detected", "pairs", "mergeable")}
    if a.json:
        (ROOT / "results" / "subject_coverage.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/subject_coverage.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
