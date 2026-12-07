# -*- coding: utf-8 -*-
"""零成本：`A74` 的配方增益能不能在**第二个题面**上复现（s3 第三题）。"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

EDGE_LO, EDGE_HI = 39.13, 78.26
SC = 3
# (标签, state 臂, conn1g/conn1h 臂)
PAIRS = [
    ("s3 第二题（A74 已成立）", ["a_q4_s3_c", "a_q4_s3_c_b2"], ["a_q4_s3_cg24", "a_q4_s3_cg24_rep"]),
    ("s3 第三题", ["a_q5_s3_c12"], ["a_q5_s3_cg24"]),
    ("s3 第三题（@3600）", ["a_q5_s3_c12"], ["a_q5_s3_cg36"]),
    ("s3 原题", ["a_p18_s3_base"], ["a_p18_s3_conn24"]),
]


def load(tags):
    rows = []
    for t in tags:
        d = ROOT / "results" / "pool_n19" / t
        if not d.exists():
            return None
        rows += [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % SC))]
    return rows or None


def rates(rows):
    n = len(rows)
    clean = [r for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return {"n": n, "med": st.median([r["len"] for r in rows]),
            "c3": sum(1 for r in rows if r["C3"] != 0) / n,
            "clean": len(clean) / n, "strict": len(strict) / n,
            "inner": (len(strict) / len(clean)) if clean else 0.0,
            "o3c": st.median([r["O3c"] for r in rows])}


def main() -> int:
    for label, ta, tb in PAIRS:
        a, b = load(ta), load(tb)
        if a is None or b is None:
            print("%-24s （缺臂：%s）" % (label, "state" if a is None else "配方"))
            continue
        A, B = rates(a), rates(b)
        m = 2.8 * math.sqrt(A["strict"] * (1 - A["strict"]) / A["n"] + B["strict"] * (1 - B["strict"]) / B["n"])
        d = B["strict"] - A["strict"]
        print("%-24s state n=%3d 严格 %.1f%%（干净稿 %.1f%%、内带 %.1f%%、C3 %.1f%%、O3c %5.1f）"
              % (label, A["n"], 100 * A["strict"], 100 * A["clean"], 100 * A["inner"], 100 * A["c3"], A["o3c"]))
        print("%-24s 配方 n=%3d 严格 %.1f%%（干净稿 %.1f%%、内带 %.1f%%、C3 %.1f%%、O3c %5.1f）"
              % ("", B["n"], 100 * B["strict"], 100 * B["clean"], 100 * B["inner"], 100 * B["c3"], B["o3c"]))
        print("%-24s ⇒ Δ %+.1fpp，MDE %.1fpp，z %+.2f；Δ内带 %+.1fpp"
              % ("", 100 * d, 100 * m, d / (m / 2.8) if m else 0, 100 * (B["inner"] - A["inner"])))
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
