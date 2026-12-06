# -*- coding: utf-8 -*-
"""三档通过率排名（只读，零调用）。

门（与 `code/band_twoside.py` 同口径）：
  · 长度门 = 600 ≤ 汉字数 ≤ 900
  · 干净稿 = 长度门 ∧ C3 == 0
  · 三档严格 = 长度门 ∧ C3 == 0 ∧ O3c ∈ [0.7H, 1.4H]，H = 55.9

人类上限（`plans/336`，n=399）：干净稿 **76.7%**、三档严格 **42.6%**。

用法：
  python -X utf8 code/qa_strict_rank.py [--min 100] [--json NAME]
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_metrics as Q  # noqa: E402

H_O3C = 55.9
LO, HI = 0.7 * H_O3C, 1.4 * H_O3C
HUMAN_CLEAN, HUMAN_STRICT = 76.7, 42.6


def strict(f: dict) -> bool:
    return Q.len_ok(f) and f["C3"] == 0 and LO <= f["O3c"] <= HI


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=100)
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    base = ROOT / "results" / "pool_n19"
    rows = []
    for d in sorted(base.glob("a_*")):
        if not d.is_dir():
            continue
        fs = Q.load(d.name)
        if len(fs) < a.min:
            continue
        n = len(fs)
        gate = 100.0 * sum(1 for f in fs if Q.len_ok(f)) / n
        clean = 100.0 * sum(1 for f in fs if Q.clean(f)) / n
        srt = 100.0 * sum(1 for f in fs if strict(f)) / n
        rows.append(dict(tag=d.name, n=n,
                         gate=round(gate, 1), clean=round(clean, 1), strict=round(srt, 1),
                         o3c=round(st.median([f["O3c"] for f in fs]), 2),
                         len=round(st.median([f["len"] for f in fs]), 0)))

    rows.sort(key=lambda r: -r["strict"])
    print("人类上限：干净稿 %.1f%%　三档严格 %.1f%%（plans/336）\n" % (HUMAN_CLEAN, HUMAN_STRICT))
    print("%-26s %4s %7s %7s %7s %7s %6s" % ("臂", "n", "门%", "干净%", "严格%", "O3c中位", "len"))
    for r in rows[:15]:
        print("%-26s %4d %7.1f %7.1f %7.1f %7.2f %6.0f"
              % (r["tag"], r["n"], r["gate"], r["clean"], r["strict"], r["o3c"], r["len"]))
    if rows:
        b = rows[0]
        print("\n最高严格档：%s  %.1f%%  ⇒ 占人类上限 %.0f%%"
              % (b["tag"], b["strict"], 100 * b["strict"] / HUMAN_STRICT))
    if a.json:
        o = ROOT / "results" / (a.json.replace(".json", "") + ".json")
        o.write_text(json.dumps(dict(human=dict(clean=HUMAN_CLEAN, strict=HUMAN_STRICT),
                                     band=[LO, HI], rows=rows), ensure_ascii=False, indent=2),
                     encoding="utf-8")
        print("落盘：%s" % o)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
