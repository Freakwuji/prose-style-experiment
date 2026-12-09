# -*- coding: utf-8 -*-
"""`plans/906`：**盲化自评**（本模型当判官，非人类）——题面 3 的 v7 稿 vs v8 稿（守卫式删词后）。
输出 A/B 顺序随机化的对照表（每对两段），映射写进 results/qa_blind906_map.json。
0 calls。
"""
import json
import os
import random
import re
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD          # noqa: E402
import band_twoside as BS         # noqa: E402
from qa_banscrub import scrub     # noqa: E402

AD.CAP[0] = 60
D = os.path.join(ROOT, "results", "pool_n19", "a_mat2_p3")
PAIRS = 8


def gates(t):
    n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
    f = BS.feat(t)
    return 764 <= n <= 809 and f["C3"] == 0 and 39.13 <= f["O3c"] <= 78.26


rnd = random.Random(906)
order = {}
out = []
for k in range(1, PAIRS + 1):
    f = os.path.join(D, "m%02d.md" % k)
    f2 = os.path.join(D, "m%02d_r2.md" % k)
    src = f2 if (os.path.exists(f2) and os.path.getsize(f2) > 100) else f
    t = AD.pipe(open(src, encoding="utf-8-sig").read().strip())
    t8, kd = scrub(t)
    if not (gates(t) and gates(t8)) or kd == 0:
        continue
    flip = rnd.random() < 0.5
    order[k] = "v7=A" if flip else "v8=A"
    a, b = (t, t8) if flip else (t8, t)
    out.append("### 第 %d 对\n\n【A】\n%s\n\n【B】\n%s\n" % (k, a, b))
json.dump(order, open(os.path.join(ROOT, "results", "qa_blind906_map.json"), "w",
                      encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n\n".join(out))
print("\n配对映射：results/qa_blind906_map.json")
