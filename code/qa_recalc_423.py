# -*- coding: utf-8 -*-
"""`plans/423`：用统一口径重算组件与前沿，并与旧数对账。零额外调用。

用法：python -X utf8 code/qa_recalc_423.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_varc as V                    # noqa: E402

AXES = ["len", "clean", "strict", "O3c", "S1", "ci", "edge_cv"]
OLD = {  # 421 的旧数（格级未加权口径）
    "len": (12.23 / 100, None, None), "clean": (10.23 / 100, None, None),
    "strict": (2.088 / 100, 3.664 / 100, 35.963 / 100),
    "O3c": (8.140, 1.700, 15.819), "S1": (0.000, 6.341, 39.186),
    "ci": (11.151, 13.785, 32.442), "edge_cv": (0.019, 0.010, 0.046),
}
BUDGETS = [500, 1000, 2000, 5000, 16000]


def main() -> int:
    print("轴        口径      σ_场景      σ_题面      σ_稿        场景率（doc-weighted）")
    new = {}
    for ax in AXES:
        c = V.components(ax)
        new[ax] = c
        unit = 100 if ax in ("len", "clean", "strict") else 1
        print("%-9s 新(doc)  %8.3f  %8.3f  %8.3f    %s"
              % (ax, c["sa"] * unit, c["sb"] * unit, c["se"] * unit,
                 " ".join("%.3f" % (v * unit) for v in c["scene_vals"])))
        o = OLD.get(ax)
        if o and o[0] is not None and o[1] is not None and o[0] > 0:
            print("%-9s 旧(格)   %8.3f  %8.3f  %8.3f    比值 %.2f×"
                  % ("", o[0], o[1], o[2], (c["sa"] or 1e-9) / o[0]))

    print("\nJ1：严格率 σ_场景 新/旧 = %.2f× ⇒ %s"
          % (new["strict"]["sa"] / OLD["strict"][0],
             "成立" if new["strict"]["sa"] / OLD["strict"][0] >= 1.5 else "未成立"))

    print("\n【前沿重算：现实档 S≤8】")
    print("预算   严格率 SE（旧 → 新）        O3c SE（旧 → 新）          edge_cv SE（旧 → 新）")
    for N in BUDGETS:
        cells = []
        for ax, oldse in (("strict", {500: 2.00, 1000: 1.51, 2000: 1.19, 5000: 1.01, 16000: 0.91}),
                          ("O3c", {500: 2.99, 1000: 2.94, 2000: 2.91, 5000: 2.89, 16000: 2.89}),
                          ("edge_cv", {500: 0.007, 1000: 0.007, 2000: 0.007, 5000: 0.007, 16000: 0.007})):
            c = new[ax]
            var, S, Q, n = V.best_design(c["sa"], c["sb"], c["se"], N, smax=8)
            se = math.sqrt(var) * (100 if ax in ("strict",) else 1)
            cells.append("%6.2f→%6.2f (S%d,Q%d,n%d)" % (oldse[N], se, S, Q, n) if ax == "strict"
                         else "%6.2f→%6.2f (S%d,Q%d,n%d)" % (oldse[N], se, S, Q, n))
        print("%-6d %-26s %-26s %s" % (N, cells[0], cells[1], cells[2]))

    c = new["strict"]
    v2, S2, Q2, n2 = V.best_design(c["sa"], c["sb"], c["se"], 2000, smax=8)
    se2 = 100 * math.sqrt(v2)
    print("\nJ2：N=2000 现实档 SE(严格率) = %.2fpp ⇒ %s"
          % (se2, "**>2pp ⇒ 421 的 J2 翻案为成立**" if se2 > 2 else "≤2pp ⇒ 不翻案（±2pp 仍买得到）"))

    print("\nJ3：419 的 n* 公式 = n_现·(SE_ΔΔ/(目标/2.8))²，其中 SE_ΔΔ 来自格内 bootstrap，**不含 σ_场景**")
    print("    ⇒ 419 全部数字不受本批影响；我上一批写的“419 的 n* 待重算”**撤销**。")

    print("\n【420 的 k* 重述】σ_场景(严格) = %.2fpp（旧报 5.18pp，第 13 条已改 2.09pp，今定 %.2fpp）"
          % (100 * c["sa"], 100 * c["sa"]))
    for h in (5.0, 2.0):
        print("    ±%.0fpp：k* = %.2f 个场景" % (h, (100 * c["sa"] / (h / 1.96)) ** 2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
