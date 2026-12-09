# -*- coding: utf-8 -*-
"""`plans/684`：**骨架级 ICC**——同一批 30 骨架 × 3 种提示词，把 `O3c`/`len`/`C3` 的方差拆成「骨架级」与「提示词级」。

用法：python -X utf8 code/qa_skel_icc.py
0 calls。只报读数，不打印正文。
"""
import json
import math
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS       # noqa: E402
import gen_pool_n19 as G        # noqa: E402
from cue_detect import cue_c3   # noqa: E402

ARMS = ["a_lenctl", "a_len780", "a_lockin"]
SKEL_DIR = os.path.join(ROOT, "results", "pool_n19", "_qa_skel_len")


def read(tag, name):
    p = os.path.join(ROOT, "results", "pool_n19", tag, name)
    if not os.path.exists(p):
        return None
    return open(p, encoding="utf-8-sig").read().strip()


def icc(groups):
    """单因素随机效应 ICC(1)。groups = list[list[float]]，每组长度相同。"""
    groups = [g for g in groups if len(g) > 1]
    k = min(len(g) for g in groups)
    m = len(groups)
    grand = sum(sum(g[:k]) for g in groups) / (m * k)
    msb = sum(k * (st.mean(g[:k]) - grand) ** 2 for g in groups) / (m - 1)
    msw = sum(sum((x - st.mean(g[:k])) ** 2 for x in g[:k]) for g in groups) / (m * (k - 1))
    if msb + (k - 1) * msw == 0:
        return 0.0
    return (msb - msw) / (msb + (k - 1) * msw)


def spearman(a, b):
    def rank(xs):
        order = sorted(range(len(xs)), key=lambda i: xs[i])
        r = [0.0] * len(xs)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for t in range(i, j + 1):
                r[order[t]] = avg
            i = j + 1
        return r
    ra, rb = rank(a), rank(b)
    n = len(a)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = math.sqrt(sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb))
    return num / den if den else 0.0


def skel_features(txt):
    lines = [l.strip() for l in txt.split("\n") if l.strip()]
    words = [w for w in re.findall(r"[\u4e00-\u9fff]{2}", txt)]
    counts = {}
    for w in words:
        counts[w] = counts.get(w, 0) + 1
    cross = sum(1 for w, c in counts.items() if c >= 2 and len(w) == 2)
    return dict(chars=G.CJK(txt), lines=len(lines), dup2=cross)


def main() -> int:
    names = sorted(os.listdir(SKEL_DIR))
    rows = {}
    feats = {}
    for f in names:
        m = re.match(r"(s\d+c\d+)\.skel\.txt$", f)
        if not m:
            continue
        name = m.group(1) + ".md"
        sk = open(os.path.join(SKEL_DIR, f), encoding="utf-8-sig").read().strip()
        feats[name] = skel_features(sk)
        per = {}
        for tag in ARMS:
            t = read(tag, name)
            if t is None:
                per[tag] = None
                continue
            per[tag] = dict(o3c=float(BS.feat(t)["O3c"]), len=float(G.CJK(t)),
                            c3=float(cue_c3(t)[0]))
        rows[name] = per
    keys = list(rows)
    print("骨架 %d 个 × 臂 %d 个" % (len(keys), len(ARMS)))
    out = {}
    for metric in ("o3c", "len", "c3"):
        groups = []
        for tag in ARMS:
            g = [rows[k][tag][metric] for k in keys if rows[k][tag]]
            groups.append(g)
        val = icc(groups)
        means = {tag: round(st.mean(g), 2) for tag, g in zip(ARMS, groups)}
        out[metric] = dict(icc=round(val, 3), means=means)
        print("  %-4s 骨架级 ICC %+.3f ｜三臂均值 %s" % (metric, val, means))
    avg_o3c = [st.mean([rows[k][t]["o3c"] for t in ARMS if rows[k][t]]) for k in keys]
    for f in ("chars", "lines", "dup2"):
        xs = [feats[k][f] for k in keys]
        rho = spearman(xs, avg_o3c)
        out["rho_" + f] = round(rho, 3)
        print("  骨架 %-6s 与平均 O3c 的 Spearman ρ = %+.3f" % (f, rho))
    p = os.path.join(ROOT, "results", "qa_skel_icc.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
