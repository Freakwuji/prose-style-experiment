# -*- coding: utf-8 -*-
"""`plans/854`：修剪失败的两类原因分解——**原生太短（<764，修剪无解）** vs **无合法切点**。"""
import json
import os
import re
import statistics as st
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G                    # noqa: E402
from qa_c3fix import fix as c3fix           # noqa: E402
from qa_o3merge import merge                # noqa: E402
from qa_trim import trim as trim_sent       # noqa: E402
from qa_trim2 import UNIT                   # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
out = {}
for sc in (2, 3, 4):
    d = os.path.join(POOL, "a_s%d_sent880conf60" % sc)
    if not os.path.isdir(d):
        continue
    pref = "s%dc" % sc
    n = short = longnocut = ok = 0
    shorts = []
    for f in sorted(os.listdir(d)):
        if not re.match(r"%s\d+_r1\.md$" % pref, f):
            continue
        raw = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
        if not raw:
            continue
        base, _, _ = c3fix(raw)
        base, _, _ = merge(base, 44)
        base, _, _ = c3fix(base)
        n0 = G.CJK(base)
        n += 1
        t = trim_sent(base)
        if 764 <= G.CJK(t) <= 809:
            ok += 1
            continue
        if n0 < 764:
            short += 1
            shorts.append(n0)
            continue
        # >809 且修剪不成功：加分句点是否存在（找最长 ≤809 前缀）
        cum = 0
        best = None
        for u in UNIT.findall(base):
            cum += len(re.findall(r"[\u4e00-\u9fff]", u))
            if cum <= 809:
                best = cum
            else:
                break
        longnocut += 1
    print("s%d n=%d 落窗=%d(%.1f%%) 原生太短=%d(%.1f%%) 太长无切点=%d(%.1f%%) 太短均值=%.1f" %
          (sc, n, ok, 100 * ok / n, short, 100 * short / n, longnocut, 100 * longnocut / n,
           (st.mean(shorts) if shorts else 0)))
    out["s%d" % sc] = dict(n=n, ok=round(ok / n, 4), short=round(short / n, 4),
                           long_nocut=round(longnocut / n, 4),
                           short_mu=round(st.mean(shorts), 1) if shorts else None)
json.dump(out, open(os.path.join(ROOT, "results", "qa_trim_fail_modes.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_trim_fail_modes.json")
