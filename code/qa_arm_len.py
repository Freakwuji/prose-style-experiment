# -*- coding: utf-8 -*-
"""`plans/428`：臂层准实验——臂的中位长度 vs 臂的严格率。零额外调用。

用法：python -X utf8 code/qa_arm_len.py
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS                     # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26
BINS = [(0, 599, "<600"), (600, 649, "600–649"), (650, 699, "650–699"),
        (700, 749, "700–749"), (750, 799, "750–799"), (800, 899, "800–899"),
        (900, 99999, "≥900")]


def arms():
    for d in sorted(POOL.iterdir()):
        if not d.is_dir() or not d.name.startswith("a_"):
            continue
        docs = list(d.glob("s*c*.md"))
        if len(docs) < 40:
            continue
        lens, strict, clean = [], 0, 0
        for f in docs:
            ft = BS.feat(f.read_text(encoding="utf-8-sig"))
            lens.append(ft["len"])
            ln = 600 <= ft["len"] <= 900
            if ln and ft["C3"] == 0:
                clean += 1
                if LO <= ft["O3c"] <= HI:
                    strict += 1
        n = len(docs)
        yield dict(tag=d.name, n=n, med=st.median(lens), mean=st.mean(lens),
                   len_rate=100.0 * sum(1 for l in lens if 600 <= l <= 900) / n,
                   clean=100.0 * clean / n, strict=100.0 * strict / n)


def rank(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def spear(x, y):
    rx, ry = rank(x), rank(y)
    mx, my = st.mean(rx), st.mean(ry)
    sx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    sy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return sum((a - mx) * (b - my) for a, b in zip(rx, ry)) / (sx * sy) if sx and sy else 0.0


def mde_pp(p1, n1, p2, n2):
    p = (p1 * n1 + p2 * n2) / (n1 + n2)
    return 100 * 2.8 * math.sqrt(max(p * (1 - p), 1e-9) * (1 / n1 + 1 / n2))


def main() -> int:
    A = list(arms())
    print("臂总数（n≥40）：%d，总稿数 %d" % (len(A), sum(a["n"] for a in A)))
    print("\n桶         臂数  总稿   中位长度均   严格率(加权)  干净稿     长度门")
    buckets = {}
    for lo, hi, name in BINS:
        sub = [a for a in A if lo <= a["med"] <= hi]
        buckets[name] = sub
        if not sub:
            print("%-10s   0" % name)
            continue
        n = sum(a["n"] for a in sub)
        w = lambda k: sum(a[k] * a["n"] for a in sub) / n
        print("%-10s %5d %6d %11.1f %13.2f%% %9.2f%% %8.2f%%"
              % (name, len(sub), n, st.mean([a["med"] for a in sub]), w("strict"), w("clean"), w("len_rate")))

    low = buckets["600–649"] + buckets["650–699"] + buckets["700–749"]
    high = buckets["750–799"] + buckets["800–899"] + buckets["≥900"]
    def agg(sub):
        n = sum(a["n"] for a in sub)
        return (sum(a["strict"] * a["n"] for a in sub) / n, n, sum(a["strict"] for a in sub) / len(sub)) if sub else (0, 0, 0)
    pl, nl, al = agg(low)
    ph, nh, ah = agg(high)
    print("\n600–749 臂：%d 个 / %d 篇，严格率 %.2f%%（臂均值 %.2f%%）" % (len(low), nl, pl, al))
    print("750+    臂：%d 个 / %d 篇，严格率 %.2f%%（臂均值 %.2f%%）" % (len(high), nh, ph, ah))
    d = pl - ph
    m = mde_pp(pl / 100, nl, ph / 100, nh)
    print("Δ = %+.2fpp，MDE = %.2fpp，z = %.2f" % (d, m, abs(d) / m if m else 0))

    r = spear([a["med"] for a in A], [a["strict"] for a in A])
    print("\n臂层 Spearman(中位长度, 严格率) = %.3f（%d 个臂）" % (r, len(A)))

    j1 = d >= 10 and (d / m if m else 0) > 1
    j2 = r < 0
    thin = [k for k, v in buckets.items() if len(v) < 3]
    print("\nJ1（Δ≥10pp 且 z>1）：%s" % ("成立" if j1 else "**未能证明**"))
    print("J2（Spearman<0）：%s（r=%.3f）" % ("成立" if j2 else "未成立", r))
    print("J3（臂数<3 的桶）：%s" % (", ".join(thin) if thin else "无"))
    print("\n注：臂是**配方**单位不是长度单位 ⇒ 生态学相关，不能当因果；同配方的不同场景被合并。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
