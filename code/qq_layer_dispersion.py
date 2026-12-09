# -*- coding: utf-8 -*-
"""把「逐对不可判定」的门槛按**层**实测出来，替代原来那句「SE≈0.086、门槛 0.17」。

背景（为什么必须重算）：正文 §2.4 曾写「单对 |Δ| < 0.17 不可逐对判定，SE ≈ 0.086——
由各批篇对层 Δ 的实测分布估得」。复核发现 **0.0867 正是 P153 的批均值 Δ**，
不是任何一层的散度；0.17 = 2×0.086 也就没有出处。两个只读评审各自指向这一处。

本脚本对每个批次算出四层离散度，并把「单格 Δ 有多少能过 2×SE」数出来：

- 单格层（篇对 × 1 篇，每条件 5 窗 × 2 顺序 = **10 次**判定）：Δ 的 SD，以及二项抽样噪声 SE；
- 篇层（每篇 6 族 × 10 = **60 次**/条件）：Δ 的 SD（= 篇聚类 CI 的散度来源）；
- 族层（6 族）：Δ 的 SD（只有 6 个单元，**不作门槛**，只作描述）；
- 批均值：Δ 与其 SE（= 篇层 SD / √20）。

同时给出：单格 Δ 中 |Δ| ≥ 2×SE 的个数、其中与批均值同号的个数——
「逐对判定」如果真要做，能被判定的只有这一小撮。

**只读记录，不重采样、不联网。**
输出：`results/qq_layer_dispersion.json`
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "qq_layer_dispersion.json"

BATCHES = [
    ("P153", "qq_p153_rank5.json", "nosim", "lean6"),
    ("P154", "qq_p154_items20.json", "nosim", "lean6"),
    ("P155", "qq_p155_xauthor.json", "nosim", "lean6"),
    ("P158", "qq_p158_abs.json", "sim", "lean6"),
    ("P159", "qq_p159_abs.json", "simback", "nosim"),
    ("P161", "qq_p161_abs.json", "simoff", "simback"),
    ("P162", "qq_p162_abs.json", "simlen", "simoff"),
    ("P163", "qq_p163_abs.json", "orphan", "simlen"),
]


def layers(rec: dict, treat: str, ctrl: str) -> dict:
    cell: dict = {}
    for r in rec.values():
        cell.setdefault((r["pair"], r["item"]), {}).setdefault(r["cond"], []).append(r["correct"])
    cells, n_per_cond = {}, 0
    for k, v in cell.items():
        if treat in v and ctrl in v:
            cells[k] = float(np.mean(v[treat]) - np.mean(v[ctrl]))
            n_per_cond = len(v[treat])
    if not cells:
        return {}
    cv = np.array(list(cells.values()))
    it: dict = {}
    pr: dict = {}
    for (p, i), dv in cells.items():
        it.setdefault(i, []).append(dv)
        pr.setdefault(p, []).append(dv)
    iv = np.array([np.mean(v) for v in it.values()])
    pv = np.array([np.mean(v) for v in pr.values()])
    # 二项抽样噪声：两条件各 n 次独立判定，取实测 p 的中位数估方差
    ps = []
    for v in cell.values():
        for c in (treat, ctrl):
            ps.append(float(np.mean(v[c])) if v[c] else 0.5)
    p_bar = float(np.median(ps))
    se_cell = float(np.sqrt(p_bar * (1 - p_bar) / n_per_cond * 2))
    thr = 2 * se_cell
    above = np.abs(cv) >= thr
    same = np.sign(cv[above]) == np.sign(cv.mean())
    return {
        "n_cell": int(len(cv)),
        "n_per_cond": int(n_per_cond),
        "cell_sd": round(float(cv.std(ddof=1)), 4),
        "cell_binom_se": round(se_cell, 4),
        "cell_threshold_2se": round(thr, 4),
        "n_cell_above_2se": int(above.sum()),
        "n_cell_above_2se_same_sign": int(same.sum()),
        "item_sd": round(float(iv.std(ddof=1)), 4),
        "item_n": int(len(iv)),
        "pair_sd": round(float(pv.std(ddof=1)), 4),
        "pair_n": int(len(pv)),
        "delta": round(float(cv.mean()), 4),
        "delta_se_item": round(float(iv.std(ddof=1) / np.sqrt(len(iv))), 4),
    }


def main() -> int:
    res = {"meta": {"what": "逐对不可判定门槛的分层实测（替代 SE≈0.086 / 0.17）",
                    "source": "results/qq_p{153,154,155,158,159,161,162,163}_*.json 的 records",
                    "note": "族层 SD 只有 6 个单元，只作描述、不作门槛；门槛只用单格层 2×SE"},
           "batches": {}}
    for name, fn, t, c in BATCHES:
        d = json.loads((ROOT / "results" / fn).read_text(encoding="utf-8"))
        rec = d["records"] if "records" in d else d
        res["batches"][name] = layers(rec, t, c)
    # 主效应三批的合并后单格层（三批同臂，可合并成 3×120 个格子）
    tris = []
    for name, fn, t, c in BATCHES[:3]:
        d = json.loads((ROOT / "results" / fn).read_text(encoding="utf-8"))
        tris.append((name, d["records"] if "records" in d else d, t, c))
    pooled_cell, pooled_it = [], {}
    for name, rec, t, c in tris:
        cell = {}
        for r in rec.values():
            cell.setdefault((r["pair"], r["item"]), {}).setdefault(r["cond"], []).append(r["correct"])
        for k, v in cell.items():
            if t in v and c in v:
                dv = float(np.mean(v[t]) - np.mean(v[c]))
                pooled_cell.append(dv)
                pooled_it.setdefault("%s|%s|%s" % (name, k[0], k[1]), dv)
    pc = np.array(pooled_cell)
    iv = np.array(list(pooled_it.values()))
    res["pooled3_cell"] = {
        "n_cell": int(len(pc)),
        "cell_sd": round(float(pc.std(ddof=1)), 4),
        "item_n": int(len(iv)),
        "item_sd": round(float(iv.std(ddof=1)), 4),
        "delta": round(float(pc.mean()), 4),
        "delta_se_item": round(float(iv.std(ddof=1) / np.sqrt(len(iv))), 4),
    }
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT)
    for k, v in res["batches"].items():
        print("  %s 单格 SD %.4f｜二项 SE %.4f｜门槛 2SE %.4f｜过门 %d/%d（同号 %d）｜篇 SD %.4f｜族 SD %.4f"
              % (k, v["cell_sd"], v["cell_binom_se"], v["cell_threshold_2se"],
                 v["n_cell_above_2se"], v["n_cell"], v["n_cell_above_2se_same_sign"],
                 v["item_sd"], v["pair_sd"]))
    p = res["pooled3_cell"]
    print("  三批合并 单格 SD %.4f｜篇 SD %.4f｜Δ %+.4f｜SE(篇) %.4f"
          % (p["cell_sd"], p["item_sd"], p["delta"], p["delta_se_item"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
