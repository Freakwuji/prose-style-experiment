# -*- coding: utf-8 -*-
"""`plans/910`：**管道幂等性**——把整套 v8 管道（修剪 + C3 + O3c 合并 + 删词）在成品上**再跑一遍**，
看门控与套话是否稳定（投放时若用户重复处理会发生什么）。0 calls。
"""
import json
import os
import re
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD          # noqa: E402
import band_twoside as BS         # noqa: E402
import qa_v5_lexical as LEX       # noqa: E402
from qa_banscrub import scrub     # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
ARMS = [("s1", "a_s1_sent950top5", "s1c", 21), ("s2", "a_s2_sent950top5", "s2c", 21),
        ("s3", "a_s3_sent950top5", "s3c", 100), ("s4", "a_s4_sent950top5", "s4c", 21)]


def g(t):
    n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
    f = BS.feat(t)
    return 764 <= n <= 809 and f["C3"] == 0 and 39.13 <= f["O3c"] <= 78.26


def v8(t):
    t, _ = scrub(AD.pipe(t))
    return t


out = {}
for nm, tag, pref, st_ in ARMS:
    d = os.path.join(POOL, tag)
    one, two, c1, c2, lens1, lens2 = [], [], [], [], [], []
    for k in range(st_, st_ + 60):
        f = os.path.join(d, "%s%02d_r1.md" % (pref, k))
        f2 = os.path.join(d, "%s%02d_r2.md" % (pref, k))
        src = f2 if (os.path.exists(f2) and os.path.getsize(f2) > 100) else f
        if not os.path.exists(src):
            continue
        raw = open(src, encoding="utf-8-sig").read().strip()
        a = v8(raw)              # 一遍
        b = v8(a)                # 二遍（成品再进管道）
        one.append(g(a)); two.append(g(b))
        c1.append(LEX.feats(a)["cliche"]); c2.append(LEX.feats(b)["cliche"])
        lens1.append(len(re.sub(r"[^\u4e00-\u9fff]", "", a)))
        lens2.append(len(re.sub(r"[^\u4e00-\u9fff]", "", b)))
    m = lambda x: sum(x) / len(x)
    print("%s n=%d | ∧ 一遍 %.1f%% → **二遍 %.1f%%** | 套话 %.4f → %.4f | 汉字 %.1f → %.1f" %
          (nm, len(one), 100 * m(one), 100 * m(two), m(c1), m(c2), m(lens1), m(lens2)))
    out[nm] = dict(n=len(one), sw=(round(100 * m(one), 1), round(100 * m(two), 1)),
                   cliche=(round(m(c1), 4), round(m(c2), 4)),
                   cjk=(round(m(lens1), 1), round(m(lens2), 1)))
json.dump(out, open(os.path.join(ROOT, "results", "qa_pipe_idem.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_pipe_idem.json")
