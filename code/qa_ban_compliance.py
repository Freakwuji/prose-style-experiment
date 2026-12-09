# -*- coding: utf-8 -*-
"""禁令遵守率：被禁词在 r1 原文与管道成品里还剩多少（`plans/890`）。"""
import os
import re
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD  # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
TOP5 = ("忽然", "微微", "轻轻", "仿佛", "空气")
ARS = {
    "s2 t950": ("a_s2_sent950t950", 2, TOP5),
    "s2 top5": ("a_s2_sent950top5", 2, TOP5),
    "s2 forb": ("a_s2_sent950forb", 2, TOP5),
    "s1 t950": ("a_s1_sent950t950", 1, TOP5),
    "s1 top5": ("a_s1_sent950top5", 1, TOP5),
    "s1 forb": ("a_s1_sent950forb", 1, TOP5),
}


def dens(t):
    cj = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
    return 1000.0 * sum(t.count(w) for w in TOP5) / cj if cj else 0.0


for name, (d, sc, words) in ARS.items():
    dd = os.path.join(POOL, d)
    if not os.path.isdir(dd):
        print("%-9s 缺目录" % name)
        continue
    a, b, n = [], [], 0
    for i in range(21, 81):
        f1 = os.path.join(dd, "s%dc%02d_r1.md" % (sc, i))
        f2 = os.path.join(dd, "s%dc%02d_r2.md" % (sc, i))
        if not os.path.exists(f1):
            continue
        raw = open(f1, encoding="utf-8-sig").read().strip()
        if not raw:
            continue
        n += 1
        a.append(dens(raw))
        b.append(dens(AD.pipe(raw)))
    print("%-9s n=%2d  TOP5 密度：r1 原文 %.3f/千字 → 成品 %.3f/千字" %
          (name, n, sum(a) / n, sum(b) / n))
