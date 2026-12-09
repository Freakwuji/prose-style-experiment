# -*- coding: utf-8 -*-
"""`plans/846`：C3 修复 vs C3 修复+O3c 合并 的**逐篇配对**检验（0 calls）。"""
import json
import math
import os
import re
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from qa_c3fix import fix as c3fix          # noqa: E402
from qa_o3merge import gates, merge        # noqa: E402
from qa_trim import trim                   # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")


def binom_two_sided(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def wilson(k: int, n: int):
    if n == 0:
        return (0.0, 0.0)
    z = 1.96
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


import argparse
ap = argparse.ArgumentParser()
ap.add_argument('--suffix', default='')
ap.add_argument('--tg', type=int, default=880)
ap.add_argument('--scenes', default='1,2,3,4')
ap.add_argument('--cap', type=int, default=44)
ap.add_argument('--out', default='qa_o3merge_paired.json')
_a = ap.parse_args()
out = {}
print("%-5s %4s |%7s |%7s |%6s |%6s |%7s |%8s |%8s" %
      ("场景", "篇", "A(基线)", "B(合并)", "b_only", "c_only", "Δpp", "精确p", "MDE≈"))
print("-" * 74)
for sc in [int(x) for x in _a.scenes.split(',')]:
    d = os.path.join(POOL, "a_s%d_sent%d%s" % (sc, _a.tg, _a.suffix))
    if not os.path.isdir(d):
        continue
    pref = "s%dc" % sc
    A = B = b_only = c_only = 0
    n = 0
    for f in sorted(os.listdir(d)):
        if not re.match(r"%s\d+_r1\.md$" % pref, f):
            continue
        with open(os.path.join(d, f), encoding="utf-8-sig") as fh:
            raw = fh.read().strip()
        if not raw:
            continue
        a, _, _ = c3fix(trim(raw))
        ga = gates(a)["sw"]
        t2, _, _ = merge(raw, _a.cap)
        t2, _, _ = c3fix(t2)
        gb = gates(trim(t2))["sw"]
        n += 1
        A += ga
        B += gb
        if ga and not gb:
            b_only += 1
        if gb and not ga:
            c_only += 1
    p = binom_two_sided(b_only, c_only)
    pa, pb = A / n, B / n
    mde = 2.8 * math.sqrt(pa * (1 - pa) / n + pb * (1 - pb) / n)
    lo, hi = wilson(c_only - b_only + n, 2 * n)      # 粗略区间（注明为近似）
    print("%-5d %4d |%6.1f%% |%6.1f%% |%6d |%6d |%+7.1f |%8.4f |%7.1fpp" %
          (sc, n, 100 * pa, 100 * pb, b_only, c_only, 100 * (pb - pa), p, 100 * mde))
    out["s%d" % sc] = dict(n=n, A=round(pa, 4), B=round(pb, 4), b_only=b_only, c_only=c_only,
                           delta=round(pb - pa, 4), p=round(p, 5), mde=round(mde, 4),
                           approx_ci=[round(lo, 3), round(hi, 3)])
json.dump(out, open(os.path.join(ROOT, "results", _a.out), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/%s" % _a.out)
