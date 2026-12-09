# -*- coding: utf-8 -*-
"""`plans/950`（0 calls）：统一工序（`_r2c`）下的**极差法两因素再分解**，与 `_r2` 表对照。

公式与 `plans/941` 完全一致：材料极差 = 三材料均值的极差；题面极差同理；
交互残差 RMS = 去掉可加效应后的残差均方根。**非参数，不做显著性检验**（`plans/918` G4）。
"""
from __future__ import annotations

import json
import math
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
D = json.load(open(os.path.join(ROOT, "results", "qa_widen_pool946.json"), encoding="utf-8"))["cells"]
TAG = {("p1", "m1"): "a_mat2_p1", ("p1", "m2"): "a_m2_p1m2", ("p1", "m3"): "a_m2_p1m3",
       ("p2", "m1"): "a_mat2_p2", ("p2", "m2"): "a_m2_p2m2", ("p2", "m3"): "a_m2_p2m3",
       ("p3", "m1"): "a_mat2_p3", ("p3", "m2"): "a_m2_p3m2", ("p3", "m3"): "a_m2_p3m3"}
OLD = {("p1", "m1"): 2.795, ("p1", "m2"): 6.443, ("p1", "m3"): 4.252,
       ("p2", "m1"): 2.893, ("p2", "m2"): 2.975, ("p2", "m3"): 3.043,
       ("p3", "m1"): 5.160, ("p3", "m2"): 5.727, ("p3", "m3"): 7.317}
PS, MS = ("p1", "p2", "p3"), ("m1", "m2", "m3")


def decomp(mu):
    mat = {m: st.mean(mu[(p, m)] for p in PS) for m in MS}
    prm = {p: st.mean(mu[(p, m)] for m in MS) for p in PS}
    g = st.mean(mu.values())
    res = [mu[(p, m)] - (prm[p] + mat[m] - g) for p in PS for m in MS]
    return dict(材料极差=round(max(mat.values()) - min(mat.values()), 3),
                题面极差=round(max(prm.values()) - min(prm.values()), 3),
                残差RMS=round(math.sqrt(st.mean(x * x for x in res)), 3),
                材料均值={k: round(v, 3) for k, v in mat.items()},
                题面均值={k: round(v, 3) for k, v in prm.items()}, 总均值=round(g, 3))


new = {(p, m): D[TAG[(p, m)]]["mu"] for p in PS for m in MS}
A, B = decomp(OLD), decomp(new)
print("=" * 92)
print("极差法再分解：`_r2` 表（plans/941）vs `_r2c` 统一工序表（plans/948）")
print("=" * 92)
print("%-12s %14s %14s %10s" % ("量", "_r2", "_r2c", "比值"))
for k in ("材料极差", "题面极差", "残差RMS"):
    print("%-12s %14.3f %14.3f %10.2f" % (k, A[k], B[k], B[k] / A[k]))
print("题面/材料      %11.2f %14.2f" % (A["题面极差"] / A["材料极差"], B["题面极差"] / B["材料极差"]))
print("总均值        %13.3f %14.3f" % (A["总均值"], B["总均值"]))
print("\n材料均值 _r2 → _r2c：", {k: (A["材料均值"][k], B["材料均值"][k]) for k in MS})
print("题面均值 _r2 → _r2c：", {k: (A["题面均值"][k], B["题面均值"][k]) for k in PS})
sc = B["总均值"] / A["总均值"]
print("\n⇒ 水平整体缩到 %.2f 倍；三项绝对量同比缩小（材料 %.2f / 题面 %.2f / 残差 %.2f）"
      % (sc, B["材料极差"] / A["材料极差"], B["题面极差"] / A["题面极差"], B["残差RMS"] / A["残差RMS"]))
print("⇒ **结构比（题面/材料）从 %.2f 到 %.2f，几乎不变** ⇒ 工序只改水平、不改方差结构"
      % (A["题面极差"] / A["材料极差"], B["题面极差"] / B["材料极差"]))
json.dump({"r2": A, "r2c": B, "ratio": {k: round(B[k] / A[k], 3) for k in ("材料极差", "题面极差", "残差RMS")},
           "struct_ratio_r2": round(A["题面极差"] / A["材料极差"], 3),
           "struct_ratio_r2c": round(B["题面极差"] / B["材料极差"], 3)},
          open(os.path.join(ROOT, "results", "qa_twofactor_r2c950.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_twofactor_r2c950.json")
