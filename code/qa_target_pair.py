# -*- coding: utf-8 -*-
"""`plans/855`：**目标 880 vs 950 的逐篇配对**（同一批起稿、同一管道），并给出失败态分解。0 calls。

用法：python -X utf8 code/qa_target_pair.py [--scene 3] [--a-tg 880 --a-sfx conf60] [--b-tg 950 --b-sfx t950]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G              # noqa: E402
from qa_c3fix import fix as c3fix     # noqa: E402
from qa_o3merge import gates, merge   # noqa: E402
from qa_trim import trim              # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")


def binom_two_sided(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def pipeline(raw):
    t, _, _ = merge(raw, 44)
    t, _, _ = c3fix(t)
    return trim(t)


def load(sc, tg, sfx):
    d = os.path.join(POOL, "a_s%d_sent%d%s" % (sc, tg, sfx))
    pref = "s%dc" % sc
    out = {}
    if not os.path.isdir(d):
        return out
    for f in sorted(os.listdir(d)):
        if not re.match(r"%s(\d+)_r1\.md$" % pref, f):
            continue
        i = int(re.match(r"%s(\d+)_r1\.md$" % pref, f).group(1))
        raw = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
        if raw:
            out[i] = raw
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=3)
    ap.add_argument("--a-tg", type=int, default=880)
    ap.add_argument("--a-sfx", default="conf60")
    ap.add_argument("--b-tg", type=int, default=950)
    ap.add_argument("--b-sfx", default="t950")
    ap.add_argument("--out", default="qa_target_pair_s3.json")
    a = ap.parse_args()
    A, B = load(a.scene, a.a_tg, a.a_sfx), load(a.scene, a.b_tg, a.b_sfx)
    keys = sorted(set(A) & set(B))
    b_only = c_only = 0
    na, nb = [], []
    short_a = short_b = 0
    for i in keys:
        ga, gb = gates(pipeline(A[i])), gates(pipeline(B[i]))
        na.append(1.0 if ga["sw"] else 0.0)
        nb.append(1.0 if gb["sw"] else 0.0)
        if ga["sw"] and not gb["sw"]:
            b_only += 1
        if gb["sw"] and not ga["sw"]:
            c_only += 1
        if not ga["win"] and ga["n"] < 764:
            short_a += 1
        if not gb["win"] and gb["n"] < 764:
            short_b += 1
    n = len(keys)
    pa, pb = st.mean(na), st.mean(nb)
    p = binom_two_sided(b_only, c_only)
    mde = 2.8 * math.sqrt(pa * (1 - pa) / n + pb * (1 - pb) / n)
    print("场景 %d  n=%d" % (a.scene, n))
    print("  ∧ 目标%d = %.1f%%   目标%d = %.1f%%   Δ = %+.1fpp" %
          (a.a_tg, 100 * pa, a.b_tg, 100 * pb, 100 * (pb - pa)))
    print("  b_only=%d  c_only=%d  精确 p=%.4f  MDE≈%.1fpp" % (b_only, c_only, p, 100 * mde))
    print("  修剪后仍太短(<764)：目标%d %d 篇(%.1f%%)  目标%d %d 篇(%.1f%%)" %
          (a.a_tg, short_a, 100 * short_a / n, a.b_tg, short_b, 100 * short_b / n))
    json.dump(dict(n=n, A=round(pa, 4), B=round(pb, 4), delta=round(pb - pa, 4),
                   b_only=b_only, c_only=c_only, p=round(p, 5), mde=round(mde, 4),
                   short_A=short_a, short_B=short_b),
              open(os.path.join(ROOT, "results", a.out), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/%s" % a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
