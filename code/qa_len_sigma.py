# -*- coding: utf-8 -*-
"""`plans/811` 修正版：**每一篇单稿都是一个样本**（臂 × index），不跨臂求平均；排除人类臂。**0 calls**。"""
from __future__ import annotations

import json
import math
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G           # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN = (764, 809)
SKIP = re.compile(r"_c3$|_rs$|_rs_c3$|k\d+$|kB$|_rew$|^a_human")
TARGET = 786


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def implied(sd):
    return 2 * phi(22.5 / sd) - 1 if sd > 0 else 1.0


def lens_of(tag, pref):
    d = os.path.join(POOL, tag)
    out = []
    for f in os.listdir(d):
        if not f.endswith(".md"):
            continue
        if pref and not re.match(r"%s\d+\.md$" % pref, f):
            continue
        with open(os.path.join(d, f), encoding="utf-8-sig") as fh:
            out.append(G.CJK(fh.read().strip()))
    return out


def report(name, vals):
    mu, sd = st.mean(vals), st.pstdev(vals)
    win = sum(1 for x in vals if WIN[0] <= x <= WIN[1]) / len(vals)
    print("%-16s %6d ｜%7.1f ｜%6.1f ｜%7.1f ｜%7.1f%% ｜%7.1f%%" %
          (name, len(vals), mu, sd, abs(mu - TARGET), 100 * win, 100 * implied(sd)))
    return dict(n=len(vals), mean=round(mu, 1), sd=round(sd, 1), off=round(abs(mu - TARGET), 1),
                win=round(win, 4), implied=round(implied(sd), 4))


print("%-16s %6s ｜%7s ｜%6s ｜%7s ｜%8s ｜%8s" %
      ("集合（逐篇）", "n", "mean", "sd", "|μ−786|", "实测落窗", "σ推落窗"))
print("-" * 82)
res = {}
for sc in (1, 2, 3, 4):
    pref = "s%dc" % sc
    allv, per = [], []
    for tag in sorted(os.listdir(POOL)):
        d = os.path.join(POOL, tag)
        if not tag.startswith("a_") or not os.path.isdir(d) or SKIP.search(tag):
            continue
        v = lens_of(tag, pref)
        if len(v) < 100:
            continue
        allv += v
        per.append((st.pstdev(v), st.mean(v), tag, sum(1 for x in v if WIN[0] <= x <= WIN[1]) / len(v)))
    res["s%d" % sc] = report("机器 场景%d 全臂" % sc, allv)
    per.sort()
    print("   最稳 3 臂：%s" % " · ".join("%s sd%.1f μ%.0f 落窗%.0f%%" % (t[:20], sd, mu, 100 * w)
                                          for sd, mu, t, w in per[:3]))
    best = min(per, key=lambda x: abs(x[1] - TARGET))
    print("   μ 最接近 786：%s μ%.0f sd%.0f 落窗%.0f%%" % (best[2][:20], best[1], best[0], 100 * best[3]))
    res["s%d_best_sd" % sc] = round(per[0][0], 1)
    print()

hum = lens_of("a_human_pub_3a", "")
if hum:
    res["human"] = report("人类 3a", hum)
json.dump(res, open(os.path.join(ROOT, "results", "qa_len_sigma.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_len_sigma.json")
