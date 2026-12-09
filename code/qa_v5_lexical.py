# -*- coding: utf-8 -*-
"""`plans/867`：v5 的「机器味」——词汇/句法层质量代理 vs 人类出版物基线。**0 calls**

用法：python -X utf8 code/qa_v5_lexical.py
输出：results/qa_v5_lexical.json
"""
from __future__ import annotations

import json
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD                 # noqa: E402
from cohesion import split_sents         # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
CJK = re.compile(r"[\u4e00-\u9fff]")

CLICHE = ["仿佛", "仿若", "宛如", "犹如", "似乎", "不禁", "顿时", "一丝", "一抹", "一阵",
          "眼神", "空气", "沉默", "忽然", "微微", "轻轻", "缓缓", "静静", "终于", "不由得",
          "忍不住", "那一刻", "心里"]
FUNC = "的了着过地得之其而就"


def feats(t: str) -> dict:
    n = len(CJK.findall(t))
    if n == 0:
        return {}
    chars = CJK.findall(t)
    bigrams = [t[i:i + 2] for i in range(len(t) - 1) if CJK.match(t[i]) and CJK.match(t[i + 1])]
    ttr_c = len(set(chars)) / len(chars)
    ttr_b = (len(set(bigrams)) / len(bigrams)) if bigrams else 0.0
    func = sum(t.count(c) for c in FUNC) / n
    cli = sum(t.count(w) for w in CLICHE) * 1000.0 / n
    ss = [s for s in split_sents(t) if CJK.search(s)]
    qe = (t.count("？") + t.count("！")) / len(ss) if ss else 0.0
    heads = [s.strip()[:2] for s in ss if len(s.strip()) >= 2]
    from collections import Counter
    cnt = Counter(heads)
    top5 = sum(c for _, c in cnt.most_common(5))
    head_share = top5 / len(heads) if heads else 0.0
    # 四字串重复覆盖率
    seen = Counter(t[i:i + 4] for i in range(len(t) - 3) if all(CJK.match(c) for c in t[i:i + 4]))
    rep = sum(v for k, v in seen.items() if v >= 2) / max(1, len(seen))
    return dict(TTR_chars=ttr_c, TTR_bigram=ttr_b, func=func, cliche=cli,
                qe=qe, head_share=head_share, quad_rep=rep, cjk=n)


def mw(xs, ys):
    """Mann-Whitney U 双侧正态近似 p（大样本，无并列校正）。"""
    n1, n2 = len(xs), len(ys)
    allv = sorted([(v, 0) for v in xs] + [(v, 1) for v in ys])
    ranks = [0.0] * len(allv)
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        r = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            ranks[k] = r
        i = j + 1
    r1 = sum(ranks[k] for k in range(len(allv)) if allv[k][1] == 0)
    u1 = r1 - n1 * (n1 + 1) / 2.0
    mu = n1 * n2 / 2.0
    sd = (n1 * n2 * (n1 + n2 + 1) / 12.0) ** 0.5
    z = (abs(u1 - mu) - 0.5) / sd if sd else 0.0
    import math
    return 2 * (1 - 0.5 * (1 + math.erf(z / 2 ** 0.5)))


v5 = []
for sc in (1, 2, 3, 4):
    d = os.path.join(POOL, "a_s%d_sent950t950" % sc)
    pref = "s%dc" % sc
    for f in sorted(os.listdir(d)):
        m = re.match(r"%s(\d+)_r1\.md$" % pref, f)
        if not m:
            continue
        i = int(m.group(1))
        p2 = os.path.join(d, "%s%02d_r2.md" % (pref, i))
        src = p2 if (os.path.exists(p2) and os.path.getsize(p2) > 100) else os.path.join(d, f)
        raw = open(src, encoding="utf-8-sig").read().strip()
        if raw:
            v5.append(feats(AD.pipe(raw)))

hd = os.path.join(POOL, "a_human_pub_3a")
hu = []
for f in sorted(os.listdir(hd)):
    if f.endswith(".md"):
        raw = open(os.path.join(hd, f), encoding="utf-8-sig").read().strip()
        if raw:
            hu.append(feats(raw))

keys = ["TTR_chars", "TTR_bigram", "func", "cliche", "qe", "head_share", "quad_rep", "cjk"]
print("%-11s %10s %10s %8s %10s" % ("指标", "v5", "人类", "比值", "MW p"))
res = {}
for k in keys:
    a = [r[k] for r in v5]
    b = [r[k] for r in hu]
    ma, mb = st.mean(a), st.mean(b)
    p = mw(a, b)
    res[k] = dict(v5=round(ma, 5), human=round(mb, 5),
                  ratio=round(ma / mb, 3) if mb else None, p=round(p, 5))
    print("%-11s %10.4f %10.4f %8.2f %10.2e" % (k, ma, mb, (ma / mb) if mb else 0, p))
json.dump(dict(v5_n=len(v5), human_n=len(hu), feats=res),
          open(os.path.join(ROOT, "results", "qa_v5_lexical.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_v5_lexical.json")
