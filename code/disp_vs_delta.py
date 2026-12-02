# -*- coding: utf-8 -*-
"""离散度 vs Δ：把「配额制造规律性」这个猜想变成可算的数。

猜想：N4 的十项硬约束（30 句 / 10 段 / 长句 8 / 短句 4 / 引号 12–18%）
      会把文本的**离散度轴**压出人类带，而正是这些轴把 Δ 顶高。
检验：在全部已入库样本上，算 Δ 与 5 根离散度轴的 Spearman 相关。
      若相关显著且方向一致（越规整 → Δ 越高），猜想值得用一轮写作去验；
      若相关接近 0，则离散度不是 Δ 的来源，本轮到此为止。

用法：python code/disp_vs_delta.py
只读。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import delta, n_chars  # noqa: E402
from gate_calibration import DISPERSION_AXES  # noqa: E402
from gate_axes import axes  # noqa: E402

V, MU, SD = RB.profile()
DIRS = ["samples_r26", "samples_r31", "samples_r32", "samples_r33", "samples_r34"]
KEYS = list(DISPERSION_AXES) + ["comma_per_sent", "quote_pct"]


def rank(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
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
    da = sum((x - ma) ** 2 for x in ra) ** 0.5
    db = sum((y - mb) ** 2 for y in rb) ** 0.5
    return num / (da * db) if da and db else 0.0


def main() -> int:
    rows = []
    for d in DIRS:
        for p in sorted((ROOT / "results" / d).glob("*.md")):
            t = p.read_text(encoding="utf-8-sig")
            a = axes(t)
            if not a:
                continue
            rows.append((p.stem, delta(t, V, MU, SD), a, n_chars(t)))
    print(f"样本 n={len(rows)}（{', '.join(DIRS)}）\n")
    ds = [r[1] for r in rows]
    print(f"Δ 中位 {sorted(ds)[len(ds)//2]:.3f}  min {min(ds):.3f}  max {max(ds):.3f}\n")
    print(f"{'轴':22s} {'Spearman(Δ, 轴)':>16s}   轴值范围（我的样本）")
    for k in KEYS:
        if k not in rows[0][2]:
            continue
        vals = [r[2][k] for r in rows]
        rho = spearman(ds, vals)
        print(f"{k:22s} {rho:+16.3f}   {min(vals):8.2f} – {max(vals):8.2f}")
    print("\n判读：|ρ|≥0.5 且方向为「越规整(低离散) → Δ 越高」才算支持猜想。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
