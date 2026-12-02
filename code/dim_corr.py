# -*- coding: utf-8 -*-
"""Δ 与单维词频的相关：找出「哪个词的用量最解释 Δ」。

在全部已入库样本上算 Spearman(Δ, 该词千字频)，按 |ρ| 排序。
只读。用法：python code/dim_corr.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import delta, n_chars  # noqa: E402

V, MU, SD = RB.profile()
DIRS = ["samples_r26", "samples_r31", "samples_r32", "samples_r33", "samples_r34"]


def rank(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a, b):
    ra, rb = rank(a), rank(b)
    n = len(ra)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    da = sum((x - ma) ** 2 for x in ra) ** 0.5
    db = sum((y - mb) ** 2 for y in rb) ** 0.5
    return num / (da * db) if da and db else 0.0


def main() -> int:
    rows = []
    for d in DIRS:
        for p in sorted((ROOT / "results" / d).glob("*.md")):
            t = p.read_text(encoding="utf-8-sig")
            L = max(1, n_chars(t))
            rows.append((p.stem, delta(t, V, MU, SD),
                         [t.count(k) * 1000.0 / L for k in V]))
    ds = [r[1] for r in rows]
    print(f"n={len(rows)}  Δ 中位 {sorted(ds)[len(ds)//2]:.3f}\n")
    out = []
    for i, k in enumerate(V):
        vals = [r[2][i] for r in rows]
        out.append((spearman(ds, vals), k, sum(vals) / len(vals), MU[i]))
    out.sort(key=lambda x: -abs(x[0]))
    print(f"{'词':6s} {'ρ(Δ,词频)':>10s} {'我的均值':>9s} {'作者均值':>9s}")
    for rho, k, mine, mu in out[:12]:
        print(f"{k!r:6s} {rho:+10.3f} {mine:9.2f} {mu:9.2f}")
    print("\n负 ρ 且我的均值低于作者均值 → 这个词我用得太少，是把它加回来就能降 Δ 的候选。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
