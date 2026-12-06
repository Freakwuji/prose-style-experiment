# -*- coding: utf-8 -*-
"""`plans/461`：P6 交互在 s1 第二题上的复验（2×2，2400/3600，零额外调用）。

R12：MDE 由脚本打印；中位 SE 用 `1.253·σ/√n`；弹性 `e = ln(dose₂/dose₁)` 的步长 = ln(3600/2400) = ln(1.5)。
"""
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
SC = 1
STEP = math.log(3600 / 2400)
CELLS = [("state", 2400, "a_q2_s1_c_2400"), ("state", 3600, "a_q2_s1_c36"),
         ("conn1h", 2400, "a_sk_conn1h_s1_2400"), ("conn1h", 3600, "a_q2_s1_ch36")]


def stat(tag):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % SC))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    return {"n": n, "med_len": st.median(lens), "sd_len": st.pstdev(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "long": sum(1 for r in rows if r["len"] > 900) / n,
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
            "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                          and EDGE_LO <= r["O3c"] <= EDGE_HI) / n}


def med_mde(a, b):
    return 2.8 * math.sqrt((1.253 * a["sd_len"]) ** 2 / a["n"] + (1.253 * b["sd_len"]) ** 2 / b["n"])


def prop_mde(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def main() -> int:
    res = {"%s_%d" % (sk, dose): stat(tag) for sk, dose, tag in CELLS}
    print("骨架     剂量     n    中位长度   SD     偏短     偏长      C3命中    长度门    干净稿    严格率")
    for sk, dose, _ in CELLS:
        r = res["%s_%d" % (sk, dose)]
        print("%-8s %5d %5d %9.1f %6.1f %7.1f%% %7.1f%% %8.1f%% %8.1f%% %8.1f%% %8.1f%%" %
              (sk, dose, r["n"], r["med_len"], r["sd_len"], 100 * r["short"], 100 * r["long"],
               100 * r["c3_flag"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"]))

    print("\n—— 剂量弹性（2400→3600，步长 ln1.5 = %.4f）——" % STEP)
    elastic = {}
    for sk in ("state", "conn1h"):
        a, b = res["%s_2400" % sk], res["%s_3600" % sk]
        e = math.log(b["med_len"] / a["med_len"]) / STEP
        elastic[sk] = e
        d = b["med_len"] - a["med_len"]
        mde = med_mde(a, b)
        print("%-8s 中位 %6.1f → %6.1f（Δ %+7.1f，MDE %6.1f，z %.2f），e = %+.4f"
              % (sk, a["med_len"], b["med_len"], d, mde, abs(d) / mde if mde else 0, e))
    print("**交互（弹性之差）** = %+.4f（判据要求 ≥ 0.15）" % (elastic["state"] - elastic["conn1h"]))

    print("\n—— 同剂量下的骨架差（`state` − `conn1h`）——")
    for dose in (2400, 3600):
        a, b = res["state_%d" % dose], res["conn1h_%d" % dose]
        d = a["med_len"] - b["med_len"]
        mde = med_mde(a, b)
        print("剂量 %d：中位 %6.1f vs %6.1f（Δ %+7.1f，MDE %6.1f，z %.2f）"
              % (dose, a["med_len"], b["med_len"], d, mde, abs(d) / mde if mde else 0))
        d3 = a["c3_flag"] - b["c3_flag"]
        m3 = prop_mde(a, b, "c3_flag")
        print("            `C3` %5.1f%% vs %5.1f%%（Δ %+5.1fpp，MDE %5.1f，z %.2f）"
              % (100 * a["c3_flag"], 100 * b["c3_flag"], 100 * d3, 100 * m3, abs(d3) / m3))

    print("\n—— 判据 ——")
    s36, c36 = res["state_3600"], res["conn1h_3600"]
    s24 = res["state_2400"]
    j1 = c36["c3_flag"] <= s36["c3_flag"] - 0.10
    print("J1（3600 格 conn1h 的 C3 ≤ state − 10pp = %.1f%%）：%.1f%% ⇒ %s"
          % (100 * s36["c3_flag"] - 10, 100 * c36["c3_flag"], "成立" if j1 else "**未能证明**"))
    j2 = s36["med_len"] >= 660
    print("J2（state 3600 中位 ≥ 660）：%.1f ⇒ %s" % (s36["med_len"], "成立" if j2 else "**未成立**"))
    j3 = (elastic["state"] - elastic["conn1h"]) >= 0.15
    print("J3（弹性差 ≥ 0.15）：%+.4f ⇒ %s"
          % (elastic["state"] - elastic["conn1h"], "成立" if j3 else "**未能证明**"))
    j4 = c36["strict"] >= s24["strict"]
    print("J4（conn1h 3600 严格率 ≥ state 2400 的 %.1f%%）：%.1f%% ⇒ %s"
          % (100 * s24["strict"], 100 * c36["strict"], "成立" if j4 else "**未成立**"))
    j5 = s36["long"] <= 0.25 and c36["long"] <= 0.25
    print("J5（两臂偏长 ≤ 25%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * s36["long"], 100 * c36["long"], "成立" if j5 else "**未成立**"))

    (ROOT / "results" / "qa_p6_s1_repl.json").write_text(
        json.dumps({"cells": res, "elasticity": elastic}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_p6_s1_repl.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
