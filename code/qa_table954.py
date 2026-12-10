# -*- coding: utf-8 -*-
"""`plans/954` §二（0 calls）：**九格最终表**——取稿优先级 `_r2d` > `_r2c` > `_lay` > 原稿。

口径 = `qa_widen_ban939.delivery`（= `measure(scrub(pipe(·))[0])`，`A584`）。不调任何 API。
"""
from __future__ import annotations

import json
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from qa_widen_ban939 import delivery   # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
HUM = 3.0113
CELLS = ["a_mat2_p1", "a_m2_p1m2", "a_m2_p1m3", "a_mat2_p2", "a_m2_p2m2",
         "a_m2_p2m3", "a_mat2_p3", "a_m2_p3m2", "a_m2_p3m3"]
PRI = ["_r2d", "_r2c", "_lay"]


def rd(p):
    return open(p, encoding="utf-8-sig").read().strip()


def ok(p):
    return os.path.exists(p) and os.path.getsize(p) > 200


rows = {}
print("=" * 104)
print("九格最终表（工序优先级 %s > 原稿；口径 = delivery）" % " > ".join(PRI))
print("%-12s %4s %8s %8s %8s %8s %7s %8s %s" %
      ("格", "n", "μ套话", "×人类", "SD", "MDE", "∧%", "764-900%", "SD/μ"))
for tag in CELLS:
    d = os.path.join(POOL, tag)
    ms = []
    for k in range(1, 61):
        base = os.path.join(d, "m%02d.md" % k)
        if not ok(base):
            continue
        pick = base
        for suf in PRI:
            f = os.path.join(d, "m%02d%s.md" % (k, suf))
            if ok(f):
                pick = f
                break
        ms.append(delivery(rd(pick)))
    c = [m["cliche"] for m in ms]
    sd = st.stdev(c)
    mde = 2.8 * sd * (2.0 / len(c)) ** 0.5
    rows[tag] = dict(n=len(c), mu=round(st.mean(c), 3), sd=round(sd, 3), mde=round(mde, 3),
                     ratio=round(sd / st.mean(c), 3),
                     win=round(100.0 * sum(1 for m in ms if m["win"]) / len(ms), 1),
                     ok=round(100.0 * sum(1 for m in ms if 764 <= m["cjk"] <= 900) / len(ms), 1),
                     cjk=round(st.mean(m["cjk"] for m in ms), 1))
    r = rows[tag]
    print("%-12s %4d %8.3f %8.2f %8.3f %8.3f %8.1f %7.1f %6.2f" %
          (tag, r["n"], r["mu"], r["mu"] / HUM, r["sd"], r["mde"], r["win"], r["ok"], r["ratio"]))
mu = [v["mu"] for v in rows.values()]
mde = [v["mde"] for v in rows.values()]
win = [v["win"] for v in rows.values()]
ratio = [v["ratio"] for v in rows.values()]
print("-" * 104)
print("套话 μ 全表范围 %.3f–%.3f ⇒ **%.2f–%.2f× 人类**；九格 ≤1.0× 人类者 **%d/9**" %
      (min(mu), max(mu), min(mu) / HUM, max(mu) / HUM, sum(1 for x in mu if x <= HUM)))
print("MDE 全表范围 %.3f–%.3f；≤1.50 者 %d/9，≤0.90 者 %d/9" %
      (min(mde), max(mde), sum(1 for x in mde if x <= 1.50), sum(1 for x in mde if x <= 0.90)))
print("∧ 全表范围 %.1f–%.1f%%" % (min(win), max(win)))
print("SD/μ 比例：%.2f–%.2f（中位 %.2f）⇒ `A593` 的比例式在低 μ 端失效（见 `A604`）" %
      (min(ratio), max(ratio), st.median(ratio)))
sys.path.insert(0, os.path.join(ROOT, "code"))
from qa_truthguard import save_json                        # A617 写前守卫
save_json(os.path.join(ROOT, "results", "qa_table954.json"), rows)
print("→ results/qa_table954.json")
