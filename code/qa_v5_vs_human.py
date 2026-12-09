# -*- coding: utf-8 -*-
"""`plans/865`：v5 成品的「语感税」——与人类出版物基线比表面节奏。**0 calls**

用法：python -X utf8 code/qa_v5_vs_human.py
输出：results/qa_v5_vs_human.json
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
from qa_o3fix import o3                  # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
CJK = re.compile(r"[\u4e00-\u9fff]")


def stats(t: str):
    n = len(CJK.findall(t))
    ss = split_sents(t)
    ss = [s for s in ss if CJK.search(s)]
    lens = [len(CJK.findall(s)) for s in ss]
    commas = t.count("，") + t.count("、")
    periods = t.count("。")
    return dict(
        n_sents=len(ss),
        sent_len=(st.mean(lens) if lens else 0.0),
        comma_per_k=(1000.0 * commas / n) if n else 0.0,
        comma_per_period=(commas / periods) if periods else 0.0,
        max_sent=(max(lens) if lens else 0),
        o3c=o3(t),
        cjk=n,
    )


def agg(rows):
    keys = rows[0].keys()
    return {k: (round(st.mean([r[k] for r in rows]), 2),
                round(st.pstdev([r[k] for r in rows]), 2)) for k in keys}


def corr(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = sum((x - mx) ** 2 for x in xs) ** 0.5
    dy = sum((y - my) ** 2 for y in ys) ** 0.5
    return num / (dx * dy) if dx and dy else 0.0


v5 = {}
for sc in (1, 2, 3, 4):
    d = os.path.join(POOL, "a_s%d_sent950t950" % sc)
    pref = "s%dc" % sc
    rows = []
    for f in sorted(os.listdir(d)):
        m = re.match(r"%s(\d+)_r1\.md$" % pref, f)
        if not m:
            continue
        i = int(m.group(1))
        p2 = os.path.join(d, "%s%02d_r2.md" % (pref, i))
        src = p2 if (os.path.exists(p2) and os.path.getsize(p2) > 100) else os.path.join(d, f)
        raw = open(src, encoding="utf-8-sig").read().strip()
        if raw:
            rows.append(stats(AD.pipe(raw)))
    if rows:
        v5["s%d" % sc] = agg(rows)

hd = os.path.join(POOL, "a_human_pub_3a")
hrows = []
for f in sorted(os.listdir(hd)):
    if not f.endswith(".md"):
        continue
    raw = open(os.path.join(hd, f), encoding="utf-8-sig").read().strip()
    if raw:
        hrows.append(stats(raw))
human = agg(hrows)

# O3c 与逗号/句号比的相关系数（v5 四场景合并样本）
pool_h = []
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
            s = stats(AD.pipe(raw))
            pool_h.append((s["comma_per_period"], s["o3c"]))
rho = corr([a for a, _ in pool_h], [b for _, b in pool_h])

print("%-6s %12s %12s %10s %10s" % ("", "v5 均值", "人类均值", "比值", "sd(v5/人)"))
for k in ("n_sents", "sent_len", "comma_per_k", "comma_per_period", "max_sent", "o3c", "cjk"):
    v = st.mean([v5[s][k][0] for s in v5])
    h = human[k][0]
    print("%-6s %12.2f %12.2f %10.2f %10s" % (k, v, h, (v / h) if h else 0,
                                              "%.1f/%.1f" % (st.mean([v5[s][k][1] for s in v5]), human[k][1])))
print("O3c 与 逗号/句号比 的相关系数 ρ = %.3f（n=%d）" % (rho, len(pool_h)))
json.dump(dict(v5=v5, human=human, rho_o3c_vs_comma=round(rho, 4)), 
          open(os.path.join(ROOT, "results", "qa_v5_vs_human.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_v5_vs_human.json")
