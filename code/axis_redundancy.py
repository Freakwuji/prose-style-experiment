# -*- coding: utf-8 -*-
"""13 轴的冗余度：作者窗口内两两 Spearman，看 1b 的「13 轴各算一分」有多少是重复计分。

只读。用法：python code/axis_redundancy.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from gate_calibration import author_windows  # noqa: E402


def rank(v: list[float]) -> list[float]:
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def spearman(a: list[float], b: list[float]) -> float:
    ra, rb = rank(a), rank(b)
    n = len(ra)
    ma, mb = sum(ra) / n, sum(rb) / n
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    da = sum((x - ma) ** 2 for x in ra) ** .5
    db = sum((y - mb) ** 2 for y in rb) ** .5
    return num / max(da * db, 1e-12)


def main() -> int:
    L = author_windows(120)
    keys = list(L[0])
    cols = {k: [w[k] for w in L] for k in keys}
    pairs = []
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            pairs.append((spearman(cols[a], cols[b]), a, b))
    pairs.sort(key=lambda x: -abs(x[0]))
    print("作者 L 带窗口 n=120，13 轴两两 Spearman（|ρ|>0.5 全列）\n")
    for rho, a, b in pairs:
        if abs(rho) > 0.5:
            print(f"  {rho:+.2f}  {a:20s} × {b}")
    strong = [p for p in pairs if abs(p[0]) > 0.7]
    print(f"\n|ρ|>0.7 的强冗余对：{len(strong)} / {len(pairs)} 对")
    print("含义：这些轴在作者语料里本来就同向变化，1b 把它们各算一分 = 同一件事数了几遍。")
    print("≠ 说这些轴没用，而是说「13/13」这个分母不是 13 个独立约束。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
