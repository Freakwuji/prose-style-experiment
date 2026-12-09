# -*- coding: utf-8 -*-
"""`plans/928` **K6 敏感性自检**（0 calls）：只用旧子集重算 μ，必须与旧批 ±10% 一致。

旧子集定义：p1m1 取 k<=30，其余取 k<=20（旧批的 n）。
若新旧两半差异巨大 ⇒ 本批新增稿与旧稿**不同协议**，两因素表不得混算。
"""
import json
import statistics as st
from pathlib import Path

ROOT = Path(".")
OLD_N = {"p1m1": 30}
CELLS = ["p1m1", "p1m2", "p1m3", "p2m1", "p2m2", "p2m3", "p3m1", "p3m2", "p3m3"]

print("%-6s %5s %8s %8s %8s %8s %8s" %
      ("格", "旧n", "旧半μ", "新半μ", "全μ", "旧半∧%", "新半∧%"))
bad = []
for c in CELLS:
    d = json.loads(Path("results/qa_run912_n60_%s.json" % c).read_text(encoding="utf-8"))
    on = OLD_N.get(c, 20)
    old = [r for r in d["rows"] if r["k"] <= on]
    new = [r for r in d["rows"] if r["k"] > on]
    mo = st.mean(r["c8"] for r in old)
    mn = st.mean(r["c8"] for r in new) if new else 0.0
    full = d["cliche_v8"]
    so = 100.0 * sum(1 for r in old if r["win"]) / len(old)
    sn = 100.0 * sum(1 for r in new if r["win"]) / len(new) if new else 0.0
    flag = "" if abs(mo - full) <= 0.10 * max(full, 1e-9) else "  ⚠️ 超 ±10%"
    if abs(mo - full) > 0.10 * max(full, 1e-9):
        bad.append(c)
    print("%-6s %5d %8.3f %8.3f %8.3f %8.1f %8.1f%s" % (c, on, mo, mn, full, so, sn, flag))
print("\nK6 判定：与全批 mu 偏离超 10%% 的格 = %s ⇒ K6 **%s**"
      % (bad if bad else "无", "未通过（新旧两半不可混算）" if bad else "通过"))

print("\n=== 落窗率（win）新旧对比：旧半 = widen 过的稿，新半 = 未 widen ===\n")
for c in CELLS:
    d = json.loads(Path("results/qa_run912_n60_%s.json" % c).read_text(encoding="utf-8"))
    on = OLD_N.get(c, 20)
    old = [r for r in d["rows"] if r["k"] <= on]
    new = [r for r in d["rows"] if r["k"] > on]
    print("%-6s 旧半 汉字 %.0f / win %.0f%% ｜ 新半 汉字 %.0f / win %.0f%%"
          % (c, st.mean(r["cjk"] for r in old), 100 * sum(r["win"] for r in old) / len(old),
             st.mean(r["cjk"] for r in new), 100 * sum(r["win"] for r in new) / len(new)))
