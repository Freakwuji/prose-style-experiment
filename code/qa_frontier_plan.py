# -*- coding: utf-8 -*-
"""`plans/421`：成本—精度前沿（分层模型 + 最优分配）。零额外调用。

用法：python -X utf8 code/qa_frontier_plan.py
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402
import qa_p3_cvgate as G               # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = {
    1: ("a_p12_v2", "a_q2_s1_b"),
    2: ("a_p17_s2_base", "a_q2_s2_b"),
    3: ("a_p18_s3_base", "a_q2_s3_b"),
    4: ("a_p13_s4_base", "a_q2_s4_b"),
}
K1 = "，、；：,;:"
LO, HI = 39.13, 78.26
BUDGETS = [500, 1000, 2000, 5000, 8000, 16000]


def cell(tag, scene):
    out = []
    for f in sorted((POOL / tag).glob("s%dc*.md" % scene)):
        t = f.read_text(encoding="utf-8-sig")
        ft = BS.feat(t)
        strict = 100.0 if (600 <= ft["len"] <= 900 and ft["C3"] == 0 and LO <= ft["O3c"] <= HI) else 0.0
        out.append({"strict": strict, "O3c": ft["O3c"], "S1": ft["S1"], "ci": ft["ci"],
                    "edge_cv": G.edge_cv(t, K1)})
    return out


CELLS = {(s, q): cell(tag, s) for s, (a, b) in PAIRS.items() for q, tag in (("old", a), ("new", b))}
AXES = ["strict", "O3c", "S1", "ci", "edge_cv"]


def components(axis):
    """返回 (σ_scene, σ_question, σ_doc) —— 均值口径的矩估计。"""
    within, q2, means = [], [], []
    for s in PAIRS:
        for q in ("old", "new"):
            within.append(st.variance(CELLS[(s, q)][axis] if False else [r[axis] for r in CELLS[(s, q)]]))
    for s in PAIRS:
        a = [r[axis] for r in CELLS[(s, "old")]]
        b = [r[axis] for r in CELLS[(s, "new")]]
        corr = (st.variance(a) / len(a) + st.variance(b) / len(b)) / 4.0
        q2.append(max(0.0, ((st.mean(b) - st.mean(a)) / 2.0) ** 2 - corr))
        means.append((st.mean(a) * len(a) + st.mean(b) * len(b)) / (len(a) + len(b)))
    var_mean = st.variance(means)
    mean_samp = st.mean([st.variance([r[axis] for r in CELLS[(s, q)]]) / len(CELLS[(s, q)])
                         for s in PAIRS for q in ("old", "new")])
    return (math.sqrt(max(0.0, var_mean - mean_samp)), math.sqrt(st.mean(q2)), math.sqrt(st.mean(within)))


def best_design(sa, sb, se, budget, smax=60):
    best = None
    for S in range(2, smax + 1):
        for Q in range(1, 9):
            n = int(budget // (S * Q))
            if n < 30:
                continue
            var = sa ** 2 / S + sb ** 2 / (S * Q) + se ** 2 / (S * Q * n)
            cand = (var, S, Q, n)
            if best is None or cand[0] < best[0]:
                best = cand
    return best


def main() -> int:
    comp = {ax: components(ax) for ax in AXES}
    print("轴        σ_场景      σ_题面      σ_稿")
    for ax in AXES:
        sa, sb, se = comp[ax]
        print("%-9s %8.3f  %8.3f  %8.3f" % (ax, sa, sb, se))

    print("\n【最优设计】预算 → (S 场景, Q 题/场景, n 稿/格)；括号内是合并均值的 SE")
    print("预算   严格率 pp           O3c 点             edge_cv")
    table = {}
    for N in BUDGETS:
        row = {}
        for ax in ("strict", "O3c", "edge_cv"):
            sa, sb, se = comp[ax]
            var, S, Q, n = best_design(sa, sb, se, N)
            row[ax] = dict(SE=math.sqrt(var), S=S, Q=Q, n=n)
        table[N] = row
        print("%-6d %-17s %-18s %-18s"
              % (N,
                 "SE %5.2f (S%2d,Q%d,n%3d)" % (row["strict"]["SE"], row["strict"]["S"], row["strict"]["Q"], row["strict"]["n"]),
                 "SE %5.2f (S%2d,Q%d,n%3d)" % (row["O3c"]["SE"], row["O3c"]["S"], row["O3c"]["Q"], row["O3c"]["n"]),
                 "SE %.3f (S%2d,Q%d,n%3d)" % (row["edge_cv"]["SE"], row["edge_cv"]["S"],
                                              row["edge_cv"]["Q"], row["edge_cv"]["n"])))

    s2, s8 = table[2000], table[8000]
    print("\nJ1：S 从 N=2000 的 %d/%d/%d → N=8000 的 %d/%d/%d ⇒ %s"
          % (s2["strict"]["S"], s2["O3c"]["S"], s2["edge_cv"]["S"],
             s8["strict"]["S"], s8["O3c"]["S"], s8["edge_cv"]["S"],
             "成立（加预算主要加场景）" if (s8["strict"]["S"] > s2["strict"]["S"] and
                                        s8["O3c"]["S"] > s2["O3c"]["S"]) else "未成立"))
    print("J2：N=2000 时 SE(严格率)=%.2fpp > 2 ⇒ %s"
          % (s2["strict"]["SE"], "成立" if s2["strict"]["SE"] > 2 else "未成立"))
    print("J3：N=2000 时 SE(edge_cv)=%.4f ≤0.01 ⇒ %s"
          % (s2["edge_cv"]["SE"], "成立" if s2["edge_cv"]["SE"] <= 0.01 else "未成立"))

    print("\n【同样 2000 次的购买力对比】")
    for ax, unit in (("strict", "pp"), ("O3c", "点"), ("S1", "点"), ("ci", "点"), ("edge_cv", "")):
        sa, sb, se = comp[ax]
        var, S, Q, n = best_design(sa, sb, se, 2000)
        print("  %-8s SE %7.3f %s   （设计 S=%d, Q=%d, n=%d）" % (ax, math.sqrt(var), unit, S, Q, n))

    print("\n注：组件估计只有 4 场景×2 题（df 小）⇒ 绝对精度不可信，相对排序可用；")
    print("    模型假设可加（无题面×场景交互）；预算未计重试浪费（实测 5–15%）。")

    print("\n【现实档：场景数封顶 8】（近中期真能做到的规模）")
    print("预算   严格率 pp           O3c 点             edge_cv")
    real = {}
    for N in BUDGETS:
        row = {}
        for ax in ("strict", "O3c", "edge_cv"):
            sa, sb, se = comp[ax]
            var, S, Q, n = best_design(sa, sb, se, N, smax=8)
            row[ax] = dict(SE=math.sqrt(var), S=S, Q=Q, n=n)
        real[N] = row
        print("%-6d %-17s %-18s %-18s"
              % (N,
                 "SE %5.2f (S%d,Q%d,n%3d)" % (row["strict"]["SE"], row["strict"]["S"], row["strict"]["Q"], row["strict"]["n"]),
                 "SE %5.2f (S%d,Q%d,n%3d)" % (row["O3c"]["SE"], row["O3c"]["S"], row["O3c"]["Q"], row["O3c"]["n"]),
                 "SE %.3f (S%d,Q%d,n%3d)" % (row["edge_cv"]["SE"], row["edge_cv"]["S"],
                                             row["edge_cv"]["Q"], row["edge_cv"]["n"])))

    print("\n【现实档：N=2000、场景封顶 8 时各轴 SE】")
    for ax, unit in (("strict", "pp"), ("O3c", "点"), ("S1", "点"), ("ci", "点"), ("edge_cv", "")):
        sa, sb, se = comp[ax]
        var, S, Q, n = best_design(sa, sb, se, 2000, smax=8)
        print("  %-8s SE %7.3f %s   （S=%d, Q=%d, n=%d）" % (ax, math.sqrt(var), unit, S, Q, n))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
