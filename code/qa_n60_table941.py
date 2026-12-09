# -*- coding: utf-8 -*-
"""`plans/941`：n=60 九格表的**格对可断言清单**与「功效为何没提升」的方差分解（0 calls）。

读数来源：`results/qa_run912_n60_*.json`（widen 补齐后重打）；
工序归属：同篇若存在 `m_kk_r2.md` 则该篇走了 widen（与 `qa_run912` 取稿规则一致）。

用法：python -X utf8 code/qa_n60_table941.py
"""
from __future__ import annotations

import json
import math
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

POOL = os.path.join(ROOT, "results", "pool_n19")
HUM = 3.0113
CELLS = ["p1m1", "p1m2", "p1m3", "p2m1", "p2m2", "p2m3", "p3m1", "p3m2", "p3m3"]
TAG = {"p1m1": "a_mat2_p1", "p1m2": "a_m2_p1m2", "p1m3": "a_m2_p1m3",
       "p2m1": "a_mat2_p2", "p2m2": "a_m2_p2m2", "p2m3": "a_m2_p2m3",
       "p3m1": "a_mat2_p3", "p3m2": "a_m2_p3m2", "p3m3": "a_m2_p3m3"}
# 旧 n=20 表（plans/920 §一，A561）：p1m1 n=30，其余 n=20；旧逐格 SD 未留档，只留范围
OLD = {"p1m1": 0.964, "p1m2": 4.293, "p1m3": 1.698, "p2m1": 0.757, "p2m2": 1.701,
       "p2m3": 0.880, "p3m1": 1.770, "p3m2": 2.696, "p3m3": 2.500}
OLD_EXCEED = {("p1m2", "p1m1"), ("p1m2", "p1m3")}
OLD_MDE_RANGE = (0.82, 1.74)


def load(c):
    d = json.load(open(os.path.join(ROOT, "results", "qa_run912_n60_%s.json" % c), encoding="utf-8"))
    rows = d["rows"]
    wid, bas = [], []
    for r in rows:
        has = os.path.exists(os.path.join(POOL, TAG[c], "m%02d_r2.md" % r["k"]))
        (wid if has else bas).append(r["c8"])
    allv = [r["c8"] for r in rows]
    return dict(n=len(rows), mu=st.mean(allv), sd=st.stdev(allv),
                sw=100.0 * sum(1 for r in rows if r["win"]) / len(rows),
                nwid=len(wid), muwid=st.mean(wid) if wid else float("nan"),
                sdwid=st.stdev(wid) if len(wid) > 1 else float("nan"),
                nbas=len(bas), mubas=st.mean(bas) if bas else float("nan"),
                sdbas=st.stdev(bas) if len(bas) > 1 else float("nan"))


T = {c: load(c) for c in CELLS}
print("=" * 96)
print("一、n=60 九格（widen 补齐后重打）；MDE_density = 2.8·SD·√(2/n)")
print("=" * 96)
print("%-6s %4s %8s %8s %11s %9s %8s %10s %10s" %
      ("格", "n", "套话", "SD", "MDE_density", "人类×", "∧%", "widen篇", "base篇"))
for c in CELLS:
    t = T[c]
    mde = 2.8 * t["sd"] * math.sqrt(2.0 / t["n"])
    print("%-6s %4d %8.3f %8.3f %11.3f %9.2f %8.1f %10d %10d" %
          (c, t["n"], t["mu"], t["sd"], mde, t["mu"] / HUM, t["sw"], t["nwid"], t["nbas"]))

print("\n" + "=" * 96)
print("二、36 个格对：|Δ| 与成对 MDE = 2.8·√((SD1²+SD2²)/2)·√(2/n)；旧列来自 plans/920（A561）")
print("=" * 96)
ver = []
for i, a in enumerate(CELLS):
    for b in CELLS[i + 1:]:
        d = abs(T[a]["mu"] - T[b]["mu"])
        sp = math.sqrt((T[a]["sd"] ** 2 + T[b]["sd"] ** 2) / 2.0)
        mde = 2.8 * sp * math.sqrt(2.0 / 60.0)
        ok = d > mde
        oldok = (a, b) in OLD_EXCEED or (b, a) in OLD_EXCEED
        ver.append((a, b, d, mde, ok, oldok))
print("%-12s %8s %11s %-10s %-10s %s" % ("格对", "|Δ|", "成对MDE", "n=60", "n=20(旧)", "变化"))
n_ok = n_new = 0
for a, b, d, mde, ok, oldok in sorted(ver, key=lambda x: -x[2]):
    if ok:
        n_ok += 1
    if ok and not oldok:
        n_new += 1
    if ok or oldok or d > 1.0:
        print("%-12s %8.3f %11.3f %-10s %-10s %s" %
              ("%s−%s" % (a, b), d, mde, "可断言" if ok else "未能证明",
               "可断言" if oldok else "未能证明",
               "★新转可断言" if (ok and not oldok) else ("退为未能证明" if (oldok and not ok) else "不变")))
print("\n⇒ 36 对中 **可断言 %d 对**（旧表仅 2 对）；其中 **由「未能证明」转为可断言 %d 对**" % (n_ok, n_new))

print("\n" + "=" * 96)
print("三、功效为何没提升：SD 膨胀来自格内工序混合（widen 篇 vs 未 widen 篇）")
print("=" * 96)
print("%-6s %8s %8s | %8s %8s %6s | %8s %8s %6s" %
      ("格", "全格μ", "全格SD", "widen μ", "widenSD", "n", "base μ", "baseSD", "n"))
pool_w, pool_b, pool_all, pool_within = [], [], [], []
for c in CELLS:
    t = T[c]
    print("%-6s %8.3f %8.3f | %8.3f %8.3f %6d | %8.3f %8.3f %6d" %
          (c, t["mu"], t["sd"], t["muwid"], t["sdwid"], t["nwid"], t["mubas"], t["sdbas"], t["nbas"]))
with open(os.path.join(ROOT, "results", "qa_n60_table941.json"), "w", encoding="utf-8") as f:
    json.dump({"cells": {c: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in T[c].items()}
                         for c in CELLS},
               "pairs": [{"a": a, "b": b, "delta": round(d, 4), "mde": round(m, 4),
                          "assertible": ok, "old_assertible": oldok} for a, b, d, m, ok, oldok in ver],
               "assertible_n": n_ok, "newly_assertible_n": n_new,
               "old_mde_range": OLD_MDE_RANGE, "human": HUM},
              f, ensure_ascii=False, indent=1)
print("→ results/qa_n60_table941.json")
