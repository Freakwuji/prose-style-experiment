# -*- coding: utf-8 -*-
"""`plans/460` + P6：骨架（`state`/`conn1h`）× 剂量（1200/1800）2×2 交互（零额外调用）。

R12：MDE 由脚本打印。中位数的 SE 用 `1.253·σ/√n`（σ 为该臂长度标准差）。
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
CELLS = [("state", 1200, "a_q4_s3_c"), ("state", 1800, "a_q4_s3_c18"),
         ("conn1h", 1200, "a_q4_s3_ch"), ("conn1h", 1800, "a_q4_s3_ch18")]


def stat(tag):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s3c*.md"))]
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
    """两臂中位差的 MDE（R12）。"""
    return 2.8 * math.sqrt((1.253 * a["sd_len"]) ** 2 / a["n"] + (1.253 * b["sd_len"]) ** 2 / b["n"])


def prop_mde(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def main() -> int:
    res = {}
    for sk, dose, tag in CELLS:
        res["%s_%d" % (sk, dose)] = stat(tag)

    print("骨架     剂量     n    中位长度   SD    偏短     偏长      C3命中    长度门    干净稿    严格率")
    for sk, dose, _ in CELLS:
        r = res["%s_%d" % (sk, dose)]
        print("%-8s %5d %5d %9.1f %6.1f %7.1f%% %7.1f%% %8.1f%% %8.1f%% %8.1f%% %8.1f%%" %
              (sk, dose, r["n"], r["med_len"], r["sd_len"], 100 * r["short"], 100 * r["long"],
               100 * r["c3_flag"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"]))

    print("\n—— 剂量弹性（1200→1800，×1.5）——")
    elastic = {}
    for sk, _, _ in ((c[0], c[1], c[2]) for c in CELLS):
        if sk in elastic:
            continue
        a, b = res["%s_1200" % sk], res["%s_1800" % sk]
        e = math.log(b["med_len"] / a["med_len"]) / math.log(1.5)
        elastic[sk] = e
        mde = med_mde(a, b)
        d = b["med_len"] - a["med_len"]
        print("%-8s 中位 %6.1f → %6.1f（Δ %+7.1f，两臂中位 MDE %6.1f，z %.2f），e = %+.4f"
              % (sk, a["med_len"], b["med_len"], d, mde, abs(d) / mde if mde else 0, e))
    print("**交互（弹性之差）** = %+.4f" % (elastic["state"] - elastic["conn1h"]))

    print("\n—— 同剂量下的骨架差（`state` − `conn1h`）——")
    for dose in (1200, 1800):
        a, b = res["state_%d" % dose], res["conn1h_%d" % dose]
        d = a["med_len"] - b["med_len"]
        mde = med_mde(a, b)
        print("剂量 %d：中位 %6.1f vs %6.1f（Δ %+7.1f，MDE %6.1f，z %.2f）"
              % (dose, a["med_len"], b["med_len"], d, mde, abs(d) / mde if mde else 0))

    print("\n—— 成品率层（交互能否分辨）——")
    for key, label in (("strict", "严格率"), ("clean", "干净稿"), ("gate", "长度门"),
                       ("c3_flag", "C3 命中率")):
        rows = []
        for sk in ("state", "conn1h"):
            a, b = res["%s_1200" % sk], res["%s_1800" % sk]
            d = b[key] - a[key]
            mde = prop_mde(a, b, key)
            rows.append((sk, d, mde))
        inter = (rows[0][1] - rows[1][1])
        mde_i = math.sqrt(rows[0][2] ** 2 + rows[1][2] ** 2) / 2.8 * 2.8   # 两差之差的 MDE
        mde_i = math.sqrt((rows[0][2] / 2.8) ** 2 + (rows[1][2] / 2.8) ** 2) * 2.8
        print("%-10s state Δ %+.1fpp（MDE %.1f）/ conn1h Δ %+.1fpp（MDE %.1f） ⇒ 交互 %+.1fpp（MDE %.1fpp，z %.2f）"
              % (label, 100 * rows[0][1], 100 * rows[0][2], 100 * rows[1][1], 100 * rows[1][2],
                 100 * inter, 100 * mde_i, abs(inter) / mde_i if mde_i else 0))

    print("\n—— `460` 判据 ——")
    b = res["state_1800"]
    print("J1（中位 ≥ 745）：%.1f ⇒ %s" % (b["med_len"], "成立" if b["med_len"] >= 745 else "**未成立**"))
    print("J2（偏短 ≤ 18.3%%）：%.1f%% ⇒ %s" % (100 * b["short"], "成立" if b["short"] <= 0.183 else "**未成立**"))
    print("J3（严格率 ≥ 28.3%%）：%.1f%% ⇒ %s" % (100 * b["strict"], "成立" if b["strict"] >= 0.283 else "**未能证明**"))
    print("J4（C3 ≤ 35%%）：%.1f%% ⇒ %s" % (100 * b["c3_flag"], "成立" if b["c3_flag"] <= 0.35 else "**未能证明**"))
    print("J5（偏长 ≤ 25%%）：%.1f%% ⇒ %s" % (100 * b["long"], "成立" if b["long"] <= 0.25 else "**未成立**"))

    (ROOT / "results" / "qa_p6_interaction.json").write_text(
        json.dumps({"cells": res, "elasticity": elastic}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_p6_interaction.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
