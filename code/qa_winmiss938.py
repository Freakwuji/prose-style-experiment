# -*- coding: utf-8 -*-
"""`plans/938` 附表：`_r2b` 为什么少落窗——长度分布与落窗失败方向（0 calls）。"""
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD              # noqa: E402
import band_twoside as BS             # noqa: E402
import qa_v5_lexical as LEX           # noqa: E402
from qa_banscrub import scrub         # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
W0, W1 = 764, 809

rows = {"_r2": [], "_r2b": []}
for tag in ("a_m2_p1m2", "a_m2_p2m3"):
    d = os.path.join(POOL, tag)
    for k in range(1, 61):
        f1 = os.path.join(d, "m%02d.md" % k)
        for suf in ("_r2", "_r2b"):
            f = os.path.join(d, "m%02d%s.md" % (k, suf))
            if not (os.path.exists(f1) and os.path.exists(f) and os.path.getsize(f) > 100):
                continue
            t = scrub(AD.pipe(open(f, encoding="utf-8-sig").read().strip()))[0]
            n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
            g = BS.feat(t)
            rows[suf].append(dict(tag=tag, k=k, n=n, win=W0 <= n <= W1 and g["C3"] == 0
                                  and 39.13 <= g["O3c"] <= 78.26,
                                  o3c=g["O3c"], c3=g["C3"], cliche=LEX.feats(t)["cliche"]))

print("%-6s %4s %8s %8s %8s %10s %10s %10s" %
      ("稿", "n", "汉字μ", "SD", "落窗%", "短于764", "长于809", "O3c越界"))
for suf, r in rows.items():
    if not r:
        continue
    ns = [x["n"] for x in r]
    print("%-6s %4d %8.1f %8.1f %8.1f %10d %10d %10d" %
          (suf, len(r), st.mean(ns), st.stdev(ns), 100.0 * sum(x["win"] for x in r) / len(r),
           sum(1 for x in r if x["n"] < W0), sum(1 for x in r if x["n"] > W1),
           sum(1 for x in r if W0 <= x["n"] <= W1 and not (39.13 <= x["o3c"] <= 78.26))))

print("\n分格落窗率：")
for suf, r in rows.items():
    for tag in ("a_m2_p1m2", "a_m2_p2m3"):
        sub = [x for x in r if x["tag"] == tag]
        if sub:
            print("  %-6s %-12s n=%2d 落窗 %5.1f%% 套话 %6.3f 汉字 %6.1f" %
                  (suf, tag, len(sub), 100.0 * sum(x["win"] for x in sub) / len(sub),
                   st.mean(x["cliche"] for x in sub), st.mean(x["n"] for x in sub)))
