# -*- coding: utf-8 -*-
"""`plans/909`：**套话词表替换敏感性**——用一份与 24 词表**完全不相交**的第二词表，
重测 人类 / v7 / v8 的套话密度。若结论（机器不比人类更套话、v8 最低）在第二词表上同样成立
⇒ 结论不依赖具体词表。0 calls。
"""
import json
import os
import re
import statistics as st
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD          # noqa: E402
from qa_banscrub import scrub     # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
# 第二词表：与 24 词表零重叠，同属"抒情套话"类别
L2 = ("心中", "不由自主", "叹息", "颤抖", "凝视", "悄然", "渐渐", "隐隐",
      "喃喃", "嘴角", "一阵", "竟然")
ARMS = {
    "人类": ("a_human_pub_3a", None, 1, 300),
    "v7 s1": ("a_s1_sent950top5", "s1c", 21, 60),
    "v7 s2": ("a_s2_sent950top5", "s2c", 21, 60),
    "v7 s3": ("a_s3_sent950top5", "s3c", 100, 60),
    "v7 s4": ("a_s4_sent950top5", "s4c", 21, 60),
}


def files(d, pref, st_, n):
    out = []
    for k in range(st_, st_ + n):
        if pref is None:
            f = os.path.join(d, "s1c%03d.md" % k)
            if os.path.exists(f):
                out.append(f)
            continue
        f = os.path.join(d, "%s%02d_r1.md" % (pref, k))
        f2 = os.path.join(d, "%s%02d_r2.md" % (pref, k))
        src = f2 if (os.path.exists(f2) and os.path.getsize(f2) > 100) else f
        if os.path.exists(src):
            out.append(src)
    return out


res = {}
for tag, (d, pref, st_, n) in ARMS.items():
    fs = files(os.path.join(POOL, d), pref, st_, n)
    for stage in (("原样", "v8") if pref else ("原样",)):
        tot, cnt = 0, {w: 0 for w in L2}
        for f in fs:
            t = open(f, encoding="utf-8-sig").read().strip()
            if not t:
                continue
            if pref:                       # 机器臂先过管道
                t = AD.pipe(t)
                if stage == "v8":
                    t, _ = scrub(t)
            tot += len(re.sub(r"[^\u4e00-\u9fff]", "", t))
            for w in L2:
                cnt[w] += t.count(w)
        dens = {w: 1000.0 * cnt[w] / tot for w in L2} if tot else {}
        key = "%s·%s" % (tag, stage)
        res[key] = dict(n=len(fs), total=round(sum(dens.values()), 4),
                        per_word={w: round(v, 3) for w, v in dens.items()})
        top = sorted(((round(v, 3), w) for w, v in dens.items() if v), reverse=True)[:4]
        print("%-12s n=%3d 第二词表密度 %.3f/千字 | 最大项 %s" %
              (key, len(fs), sum(dens.values()),
               "、".join("%s%.2f" % (w, v) for v, w in top)))
json.dump(res, open(os.path.join(ROOT, "results", "qa_cliche2.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_cliche2.json")
