# -*- coding: utf-8 -*-
"""`plans/486`：跨场景的配方增益表（同题面内 state@1200 vs 高剂量骨架臂），零成本。"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

EDGE_LO, EDGE_HI = 39.13, 78.26
PAIRS = [
    # (场景, 题面, state 臂, 配方臂, 配方说明)
    (1, "原题", "a_p34_s1_base", "a_sk_conn1h_s1_3600", "conn1h@3600"),
    (2, "原题", "a_p17_s2_base", "a_sk_conn1h_s23_1200", "conn1h@1200"),
    (3, "第二题", "a_q4_s3_c", "a_q4_s3_cg24", "conn1g@2400"),
    (3, "第三题", "a_q5_s3_c12", "a_q5_s3_cg24", "conn1g@2400"),
    (3, "第三题", "a_q5_s3_c12", "a_q5_s3_cg36", "conn1g@3600"),
    (4, "第三题", "a_q3_s4_c", "a_q5_s4_cg36", "conn1g@3600"),
]


def rates(sc, tag):
    d = ROOT / "results" / "pool_n19" / tag
    files = sorted(d.glob("s%dc*.md" % sc))
    if not files:
        return None
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    n = len(rows)
    clean = [r for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return {"n": n, "med": st.median([r["len"] for r in rows]),
            "c3": sum(1 for r in rows if r["C3"] != 0) / n,
            "clean": len(clean) / n, "strict": len(strict) / n,
            "o3c": st.median([r["O3c"] for r in rows])}


def main() -> int:
    print("%-3s %-5s %-20s %4s %7s %7s %8s %8s %7s %7s %5s" %
          ("场景", "题面", "配方", "n", "中位", "C3", "干净稿", "严格率", "Δ", "MDE", "z"))
    for sc, q, ta, tb, note in PAIRS:
        A, B = rates(sc, ta), rates(sc, tb)
        if A is None or B is None:
            print("s%d %-5s %-20s （缺臂）" % (sc, q, note))
            continue
        m = 2.8 * math.sqrt(A["strict"] * (1 - A["strict"]) / A["n"] + B["strict"] * (1 - B["strict"]) / B["n"])
        d = B["strict"] - A["strict"]
        print("%-3d %-5s %-20s %4d %7.1f %6.1f%% %7.1f%% %7.1f%% %+6.1fpp %6.1fpp %+5.2f"
              % (sc, q, note, B["n"], B["med"], 100 * B["c3"], 100 * B["clean"], 100 * B["strict"],
                 100 * d, 100 * m, d / (m / 2.8) if m else 0))
        print("%-3s %-5s %-20s %4d %7.1f %6.1f%% %7.1f%% %7.1f%%   （基线）" %
              ("", "", "state@1200", A["n"], A["med"], 100 * A["c3"], 100 * A["clean"], 100 * A["strict"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
