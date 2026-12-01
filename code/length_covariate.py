#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M4：长度协变量（0 次新生成，用现有 36 份样本）。

模型（每场景 × 每口径一条）：
    d_s = b0 + b1 * log(chars_s) + Σ γ_a · 1[arm = a] + ε      （OLS，A 为参照臂）
关心两件事：
  1) b1 是否可辨（若 CI 跨 0 → "未检出长度效应"，不是"长度无影响"）；
  2) 把臂均值调整到共同长度（全样本 log 字数均值）后，四臂排序是否变化。

另做非参核对：只取字数 1000–1250 的样本，直接重算臂均距离，与全样本排序比对。

已知弱点：每臂每场景 3 份（6 臂共 18 份/场景），自由度 11，b1 功效很低。结论只能落在"长度能否解释臂间差"。
"""
import json
import math
from pathlib import Path

from metrics import MAIN_METRICS, n_chars
from stats import composite_distance, mean

ROOT = Path(__file__).resolve().parent.parent
BASE = json.loads((ROOT / "results" / "baseline.json").read_text(encoding="utf-8"))


def load_samples():
    out = []
    for fn in ("results.json", "results_m2.json"):
        d = json.loads((ROOT / "results" / fn).read_text(encoding="utf-8"))
        for s in d["samples"]:
            out.append({"arm": s["arm"], "scene": s["scene"], "chars": s["metrics"]["chars"],
                        "metrics": s["metrics"], "id": s["id"]})
    return out


SAMPLES = load_samples()
ARMS = ["A", "A2", "B", "C", "D", "E"]
CELLS = [("dialogue", "chapters"), ("dialogue", "dialogue_dense"),
         ("combat", "chapters"), ("combat", "action_dense")]


def design_matrix(rows):
    """列：截距、log(chars)、5 个臂哑变量（参照 A）。"""
    X = []
    for r in rows:
        v = [1.0, math.log(r["chars"])]
        for a in ARMS[1:]:
            v.append(1.0 if r["arm"] == a else 0.0)
        X.append(v)
    return X


def ols(X, y):
    n, k = len(X), len(X[0])
    XtX = [[sum(X[i][a] * X[i][b] for i in range(n)) for b in range(k)] for a in range(k)]
    Xty = [sum(X[i][a] * y[i] for i in range(n)) for a in range(k)]
    # 高斯消元（k ≤ 7，直接做）
    A = [row[:] + [Xty[i]] for i, row in enumerate(XtX)]
    for c in range(k):
        p = max(range(c, k), key=lambda r: abs(A[r][c]))
        A[c], A[p] = A[p], A[c]
        piv = A[c][c]
        A[c] = [v / piv for v in A[c]]
        for r in range(k):
            if r != c and A[r][c]:
                f = A[r][c]
                A[r] = [vr - f * vc for vr, vc in zip(A[r], A[c])]
    beta = [A[i][k] for i in range(k)]
    resid = [y[i] - sum(X[i][j] * beta[j] for j in range(k)) for i in range(n)]
    ss_res = sum(e * e for e in resid)
    ybar = mean(y)
    ss_tot = sum((v - ybar) ** 2 for v in y)
    df = n - k
    s2 = ss_res / df
    # (X'X)^-1 对角：对单位矩阵逐列回代
    inv_diag = []
    for c in range(k):
        e = [0.0] * k
        e[c] = 1.0
        A2 = [row[:] + [e[i]] for i, row in enumerate(XtX)]
        for cc in range(k):
            p = max(range(cc, k), key=lambda r: abs(A2[r][cc]))
            A2[cc], A2[p] = A2[p], A2[cc]
            piv = A2[cc][cc]
            A2[cc] = [v / piv for v in A2[cc]]
            for r in range(k):
                if r != cc and A2[r][cc]:
                    f = A2[r][cc]
                    A2[r] = [vr - f * vc for vr, vc in zip(A2[r], A2[cc])]
        inv_diag.append(A2[c][k])
    se = [math.sqrt(max(s2 * inv_diag[j], 0.0)) for j in range(k)]
    return beta, se, df, (1 - ss_res / ss_tot if ss_tot else float("nan")), s2


def t_p_two(t, df):
    """双侧 p：数值积分 t 分布密度求 CDF（无 scipy）。"""
    def pdf(x):
        return math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi) \
            * (1 + x * x / df) ** (-(df + 1) / 2)
    t = abs(t)
    n = 2000
    h = t / n
    s = pdf(0) + pdf(t) + 4 * sum(pdf(h * (2 * i - 1)) for i in range(1, n // 2 + 1)) \
        + 2 * sum(pdf(h * 2 * i) for i in range(1, n // 2))
    cdf = 0.5 + s * h / 3
    return max(0.0, min(1.0, 2 * (1 - cdf)))


def cell_analysis(scene, bname):
    base = BASE[bname]
    rows = []
    for s in SAMPLES:
        if s["scene"] != scene:
            continue
        d = composite_distance(s["metrics"], base["mu"], base["sigma"])
        rows.append({**s, "d": d})
    X = design_matrix(rows)
    y = [r["d"] for r in rows]
    beta, se, df, r2, _s2 = ols(X, y)
    b1, b1se = beta[1], se[1]
    t = b1 / b1se if b1se else float("nan")
    p = t_p_two(t, df)
    ml = mean([math.log(r["chars"]) for r in rows])
    raw = {a: mean([r["d"] for r in rows if r["arm"] == a]) for a in ARMS}
    adj = {}
    for a in ARMS:
        sub = [r for r in rows if r["arm"] == a]
        adj[a] = mean([r["d"] - b1 * (math.log(r["chars"]) - ml) for r in sub])
    band = [r for r in rows if 1000 <= r["chars"] <= 1250]
    band_means = {a: mean([r["d"] for r in band if r["arm"] == a])
                  for a in ARMS if any(r["arm"] == a for r in band)}
    return {
        "n": len(rows), "df": df,
        "chars_mean_by_arm": {a: round(mean([r["chars"] for r in rows if r["arm"] == a]), 1)
                              for a in ARMS},
        "chars_range": [min(r["chars"] for r in rows), max(r["chars"] for r in rows)],
        "b1_log_chars": round(b1, 4), "se": round(b1se, 4), "t": round(t, 3),
        "p_two_sided": round(p, 4), "r2": round(r2, 4),
        "b1_ci95": [round(b1 - 2.201 * b1se, 4), round(b1 + 2.201 * b1se, 4)],  # t(0.975, 11)=2.201
        "arm_dummies": {a: [round(beta[2 + i], 4), round(se[2 + i], 4)] for i, a in enumerate(ARMS[1:])},
        "mean_distance_raw": {a: round(v, 4) for a, v in raw.items()},
        "mean_distance_adjusted": {a: round(v, 4) for a, v in adj.items()},
        "order_raw": sorted(ARMS, key=lambda a: raw[a]),
        "order_adjusted": sorted(ARMS, key=lambda a: adj[a]),
        "band_n": len(band),
        "band_means": {a: round(v, 4) for a, v in band_means.items()},
        "band_order": sorted(band_means, key=lambda a: band_means[a]),
    }


out = {"note": "长度协变量：d_s = b0 + b1*log(chars) + 臂哑变量；臂均值调整到共同长度后重排", "cells": {}}
for scene, bname in CELLS:
    r = cell_analysis(scene, bname)
    out["cells"][f"{scene}|{bname}"] = r
    print(f"\n[{scene} × {bname}] n={r['n']} df={r['df']} R²={r['r2']}")
    print(f"  b1(log chars) = {r['b1_log_chars']:+.4f} ± {r['se']:.4f}  t={r['t']:+.3f} p={r['p_two_sided']:.4f}"
          f"  95%CI {r['b1_ci95']}")
    print("  原始排序:  " + " < ".join(r["order_raw"]))
    print(f"  原始均值:  " + "  ".join(f"{a}={r['mean_distance_raw'][a]:.4f}" for a in r["order_raw"]))
    print(f"  调整后:    " + "  ".join(f"{a}={r['mean_distance_adjusted'][a]:.4f}" for a in r["order_adjusted"]))
    if r["band_means"]:
        print(f"  字数带 {r['band_n']} 份: " + "  ".join(f"{a}={r['band_means'][a]:.4f}" for a in r["band_order"]))

dest = ROOT / "results" / "length_covariate.json"
dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\n写入 {dest}")
