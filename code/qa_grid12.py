# -*- coding: utf-8 -*-
"""12 格全表读数（4 语域 × 3 题面）＋两向分解＋序稳定性检验。0 calls。"""
from __future__ import annotations

import json
import math
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD                              # noqa: E402
from qa_banscrub import scrub                         # noqa: E402
from qa_widen_ban937 import measure                   # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
HUMAN = 3.0113
PRI = ["_r2d", "_r2c", "_lay"]
REG = {"mat2": "小说叙事", "mat3": "新闻通稿", "mat4": "学术摘要", "mat5": "公文通知"}
OUT = os.path.join(ROOT, "results", "qa_grid12.json")


def ok(p):
    return os.path.exists(p) and os.path.getsize(p) > 200


def pick(tag, k):
    d = os.path.join(POOL, tag)
    b = os.path.join(d, "m%02d.md" % k)
    if not ok(b):
        return None
    for s in PRI:
        f = os.path.join(d, "m%02d%s.md" % (k, s))
        if ok(f):
            return f
    return b


def stats(tag, n=60):
    mus = []
    for k in range(1, n + 1):
        p = pick(tag, k)
        if not p:
            continue
        t = scrub(AD.pipe(open(p, encoding="utf-8-sig").read().strip()))[0]
        mus.append(measure(t)["cliche"])
    if not mus:
        return None
    m = len(mus)
    sd = st.stdev(mus)
    return dict(n=m, mu=round(st.mean(mus), 3), sd=round(sd, 3),
                mde=round(2.8 * sd * math.sqrt(2.0 / m), 3))


def ci(s1, s2, n1=60, n2=60):
    return round(2.8 * math.sqrt((s1 ** 2 + s2 ** 2) / (n1 + n2)) * math.sqrt(2.0), 3)


def main():
    grid = {}
    for m in REG:
        for p in ("p1", "p2", "p3"):
            tag = "a_%s_%s" % (m, p)
            s = stats(tag)
            if s:
                grid[tag] = s
                print("%-12s %-6s μ=%-6s sd=%-6s mde=%-6s n=%d"
                      % (tag, REG[m], s["mu"], s["sd"], s["mde"], s["n"]), flush=True)

    res = dict(grid=grid, reg=REG)
    # 表
    print("\n== 4 语域 × 3 题面（μ）==")
    hdr = "%-8s" % "语域" + "".join("%10s" % p for p in ("p1", "p2", "p3"))
    print(hdr)
    for m, name in REG.items():
        row = "%-8s" % name
        for p in ("p1", "p2", "p3"):
            s = grid.get("a_%s_%s" % (m, p))
            row += "%10s" % (s["mu"] if s else "—")
        print(row)

    # 序检验：每对题面下语域排序是否一致
    print("\n== 序稳定性（每对题面的语域排序）==")
    orders = {}
    for p in ("p1", "p2", "p3"):
        ms = [(m, grid["a_%s_%s" % (m, p)]["mu"]) for m in REG if "a_%s_%s" % (m, p) in grid]
        ms.sort(key=lambda x: -x[1])
        orders[p] = [REG[m] for m, _ in ms]
        print("  %s: %s" % (p, " > ".join("%s(%s)" % (REG[m], v) for m, v in ms)))
    res["orders"] = orders
    res["order_pairs"] = {}
    for a, b in (("p1", "p2"), ("p1", "p3"), ("p2", "p3")):
        common = [x for x in orders[a] if x in orders[b]]
        same = orders[a] == orders[b] if len(orders[a]) == len(orders[b]) else None
        res["order_pairs"]["%s-%s" % (a, b)] = dict(identical=same, a=orders[a], b=orders[b])
        print("  %s vs %s：完全同序=%s" % (a, b, same))

    # 邻位可分辨性（高 μ 噪声 0.46 作参照）
    print("\n== 邻位差 vs 生成噪声 0.46（A628）==")
    adj = []
    for p in ("p1", "p2", "p3"):
        ms = sorted([(m, grid["a_%s_%s" % (m, p)]) for m in REG if "a_%s_%s" % (m, p) in grid],
                    key=lambda x: -x[1]["mu"])
        for i in range(len(ms) - 1):
            (m1, s1), (m2, s2) = ms[i], ms[i + 1]
            d = round(s1["mu"] - s2["mu"], 3)
            c = ci(s1["sd"], s2["sd"])
            adj.append(dict(premise=p, hi=REG[m1], lo=REG[m2], delta=d, ci=c,
                            distinguishable=(abs(d) > max(c, 0.46))))
            print("  %s %s−%s = %+.3f ±%.3f ｜ 可分辨(>max(CI,0.46))=%s"
                  % (p, REG[m1], REG[m2], d, c, abs(d) > max(c, 0.46)))
    res["adjacent"] = adj

    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n→ %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
