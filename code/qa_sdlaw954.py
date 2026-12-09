# -*- coding: utf-8 -*-
"""`plans/954` §三（0 calls）：**SD–μ 关系修正拟合**（`A604` 的证据）。

`A593` 冻结的是比例式 SD ≈ 0.65·μ（由高 μ 段拟合）。本脚本检验其在低 μ 段是否成立，
并改拟合为加性形式 SD ≈ a + b·μ，给出 **MDE 硬地板**。输入仅 `results/qa_table954.json`。
"""
from __future__ import annotations

import json
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
TAB = os.path.join(ROOT, "results", "qa_table954.json")
OUT = os.path.join(ROOT, "results", "qa_sdlaw954.json")
MDE_K = 2.8 * (2.0 / 60.0) ** 0.5          # n=60 时的 MDE 系数

R = json.load(open(TAB, encoding="utf-8"))
pts = [(v["mu"], v["sd"]) for v in R.values()]
n = len(pts)
mx = st.mean(p[0] for p in pts)
my = st.mean(p[1] for p in pts)
b = sum((x - mx) * (y - my) for x, y in pts) / sum((x - mx) ** 2 for x, _ in pts)
a = my - b * mx
r = (sum((x - mx) * (y - my) for x, y in pts) /
     ((sum((x - mx) ** 2 for x, _ in pts) ** 0.5) * (sum((y - my) ** 2 for _, y in pts) ** 0.5)))
print("旧律 `A593`：SD = 0.65·μ（比例形式，由高 μ 段拟合）")
print("本表 n=%d：μ %.3f–%.3f，SD %.3f–%.3f" %
      (n, min(x for x, _ in pts), max(x for x, _ in pts),
       min(y for _, y in pts), max(y for _, y in pts)))
print("实测 SD/μ：均值 %.2f、中位 %.2f、范围 %.2f–%.2f ⇒ 远高于 0.65 ⇒ **比例式在低 μ 段失效**" %
      (st.mean(y / x for x, y in pts), st.median(y / x for x, y in pts),
       min(y / x for x, y in pts), max(y / x for x, y in pts)))
print("加性拟合：**SD ≈ %.3f + %.3f·μ**（r = %.3f）" % (a, b, r))
for x, y in sorted(pts):
    print("   μ %.3f ⇒ 预测 SD %.3f  实测 %.3f  残差 %+.3f" % (x, a + b * x, y, y - (a + b * x)))
lo = min(x for x, _ in pts)
floor_sd = a + b * lo
print("⇒ SD 地板（μ 取全表最小 %.3f）≈ %.3f ⇒ 对应 MDE = %.3f；全表实测最小 MDE %.3f（差 %.3f）" %
      (lo, floor_sd, MDE_K * floor_sd, min(v["mde"] for v in R.values()),
       abs(min(v["mde"] for v in R.values()) - MDE_K * floor_sd)))
print("⇒ **压 μ 只能压掉比例项 b·μ；加性项 a=%.3f 压不掉 ⇒ MDE 硬地板 ≈ %.3f**" % (a, MDE_K * a))
json.dump({"a": round(a, 4), "b": round(b, 4), "r": round(r, 4), "n": n,
           "mde_coeff": round(MDE_K, 4),
           "ratio_mean": round(st.mean(y / x for x, y in pts), 3),
           "ratio_median": round(st.median(y / x for x, y in pts), 3),
           "sd_floor_at_min_mu": round(floor_sd, 3),
           "mde_floor_total": round(MDE_K * floor_sd, 3),
           "mde_floor_additive_only": round(MDE_K * a, 3),
           "resid": [[round(x, 3), round(y, 3), round(y - (a + b * x), 3)] for x, y in sorted(pts)]},
          open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("→ results/qa_sdlaw954.json")
