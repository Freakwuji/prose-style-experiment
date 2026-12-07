# -*- coding: utf-8 -*-
"""`plans/489`：把 `A82` 的"守恒"放到其它题面上检验——两个因子是同向动还是互换？"""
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
CASES = [
    ("s3 第二题", 3, "state@1200", "a_q4_s3_c"),
    ("s3 第二题", 3, "conn1g@2400", "a_q4_s3_cg24"),
    ("s3 第三题", 3, "state@1200", "a_q5_s3_c12"),
    ("s3 第三题", 3, "conn1g@3600", "a_q5_s3_cg36"),
    ("s1 原题", 1, "state@1200", "a_p34_s1_base"),
    ("s1 原题", 1, "conn1h@3600", "a_sk_conn1h_s1_3600"),
    ("s4 第三题", 4, "state@1200", "a_q3_s4_c"),
    ("s4 第三题", 4, "conn1g@4800", "a_q5_s4_cg48"),
    ("s4 第三题", 4, "conn1g@4800+tk", "a_q5_s4_cg48_tk"),
]


def rates(sc, tag):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % sc))]
    n = len(rows)
    clean = [r for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return {"n": n, "clean": len(clean) / n,
            "inner": (len(strict) / len(clean)) if clean else 0.0,
            "strict": len(strict) / n}


def main() -> int:
    print("%-11s %-16s %4s %8s %8s %8s %8s" % ("题面", "臂", "n", "干净稿", "内带率", "乘积", "严格率"))
    prev = {}
    for name, sc, arm, tag in CASES:
        r = rates(sc, tag)
        print("%-11s %-16s %4d %7.1f%% %7.1f%% %7.1f%% %7.1f%%"
              % (name, arm, r["n"], 100 * r["clean"], 100 * r["inner"],
                 100 * r["clean"] * r["inner"], 100 * r["strict"]))
        if name in prev:
            p = prev[name]
            dc, di, ds = (r["clean"] - p["clean"], r["inner"] - p["inner"], r["strict"] - p["strict"])
            same = "同向" if dc * di > 0 else "反向"
            print("%-11s %-16s      Δ干净稿 %+6.1fpp  Δ内带 %+6.1fpp（%s）  Δ严格率 %+6.1fpp"
                  % ("", "vs 上一行", 100 * dc, 100 * di, same, 100 * ds))
        prev[name] = r
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
