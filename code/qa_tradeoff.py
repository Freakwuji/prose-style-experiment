# -*- coding: utf-8 -*-
"""`plans/656`：**臂级 `sent_cv` × 严格率的相关**——「像人 vs 过判据」是全线权衡还是局部现象（0 calls）。"""
import glob
import json
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS       # noqa: E402
import cohesion as CO           # noqa: E402
import gen_pool_n19 as G        # noqa: E402
from cue_detect import cue_c3   # noqa: E402

BAND = (39.13, 78.26)


def sent_cv(t):
    ss = [s for s in CO.split_sents(t) if s.strip()]
    L = [G.CJK(s) for s in ss] or [0]
    m = sum(L) / len(L)
    sd = st.pstdev(L) if len(L) > 1 else 0.0
    return sd / m if m else 0.0


def strict(t, n, c3, o3c):
    return 600 <= n <= 900 and c3 == 0 and BAND[0] <= o3c <= BAND[1]


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def pearson(x, y):
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sx = (sum((v - mx) ** 2 for v in x)) ** .5
    sy = (sum((v - my) ** 2 for v in y)) ** .5
    if sx == 0 or sy == 0:
        return 0.0
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


def spearman(x, y):
    return pearson(ranks(x), ranks(y))


def residual(y, x):
    """y 对 x 的秩线性残差。"""
    rx, ry = ranks(x), ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxx = sum((v - mx) ** 2 for v in rx) or 1.0
    b = sum((a - mx) * (c - my) for a, c in zip(rx, ry)) / sxx
    return [c - (my + b * (a - mx)) for a, c in zip(rx, ry)]


def main() -> int:
    base = os.path.join(ROOT, "results", "pool_n19")
    arms = []
    pooled_cv, pooled_str = [], []
    for d in sorted(os.listdir(base)):
        p = os.path.join(base, d)
        if not os.path.isdir(p) or d.startswith("a_human"):
            continue
        fs = sorted(glob.glob(os.path.join(p, "s*c*.md")))
        if len(fs) < 100:
            continue
        cvs, ss, ls = [], [], []
        for f in fs:
            t = open(f, encoding="utf-8-sig").read().strip()
            n = G.CJK(t)
            c3 = cue_c3(t)[0]
            o = BS.feat(t)["O3c"]
            cv = sent_cv(t)
            cvs.append(cv)
            ls.append(n)
            ss.append(1 if strict(t, n, c3, o) else 0)
            pooled_cv.append(cv)
            pooled_str.append(ss[-1])
        arms.append(dict(tag=d, n=len(fs), cv=st.median(cvs), strict=sum(ss) / len(ss), ln=st.median(ls)))
    x = [a["cv"] for a in arms]
    y = [a["strict"] for a in arms]
    l = [a["ln"] for a in arms]
    rho = spearman(x, y)
    print("臂级 N=%d ｜Spearman ρ(sent_cv, 严格率) = %.3f" % (len(arms), rho))
    ry, rx = residual(y, l), residual(x, l)
    print("偏相关（控篇幅，秩残差）ρ = %.3f" % pearson(rx, ry))
    print("篇级 pooled N=%d ｜Spearman ρ = %.3f" % (len(pooled_cv), spearman(pooled_cv, pooled_str)))

    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxx = sum((v - mx) ** 2 for v in x) or 1.0
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    a0 = my - b * mx
    print("拟合：严格率 = %.3f + %.3f·sent_cv" % (a0, b))
    print("人类点 sent_cv 0.592 ⇒ 预测严格率 %.1f%%（人类实际 42.0%%）" % (100 * (a0 + b * 0.592)))
    hi = sorted(arms, key=lambda r: -r["cv"])[:5]
    lo = sorted(arms, key=lambda r: r["cv"])[:5]
    print("\nCV 最高 5 臂：" + "｜".join("%s %.3f→%.0f%%" % (r["tag"][:22], r["cv"], 100 * r["strict"]) for r in hi))
    print("CV 最低 5 臂：" + "｜".join("%s %.3f→%.0f%%" % (r["tag"][:22], r["cv"], 100 * r["strict"]) for r in lo))
    p = os.path.join(ROOT, "results", "qa_tradeoff.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(dict(rho_arm=round(rho, 4), rho_partial=round(pearson(rx, ry), 4),
                       rho_pooled=round(spearman(pooled_cv, pooled_str), 4),
                       fit=[round(a0, 4), round(b, 4)],
                       pred_human=round(100 * (a0 + b * 0.592), 2),
                       arms=[dict(tag=r["tag"], n=r["n"], cv=round(r["cv"], 4),
                                  strict=round(r["strict"], 4), ln=r["ln"]) for r in arms]),
                  fh, ensure_ascii=False, indent=1)
    print("\n→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
