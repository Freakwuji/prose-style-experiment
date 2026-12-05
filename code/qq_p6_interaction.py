"""P15：骨架 × 配方的可分性交互（`plans/266`）。纯本地，0 次生成调用。

四格 2×2（场景 1，n=70/格），用已验证的 |d| 与 AUC 问"可分性有没有交互"，
补齐 A 线只测 C 单轴的视角。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402
from qq_scene_transfer import half_auc_same  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_p6_interaction.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REPS = 200
B_L2 = 1000
B_AUC = 200
REPS_IN = 100

CELLS = {
    "state_base": ("seam2_1", None, 70),
    "chain_base": ("sk_chain_base", None, 70),
    "state_nofig": ("a_p6_state_nofig", 1, 70),
    "chain_nofig": ("a_p6_chain_nofig", 1, 70),
}


def mat(tag: str, scene: int | None, lim: int) -> np.ndarray:
    fs = sorted((POOL / tag).glob("*.md"))
    if scene is not None:
        fs = [p for p in fs if p.name.startswith("s%dc" % scene)]
    fs = fs[:lim]
    rows = []
    for p in fs:
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float)


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    rng = np.random.default_rng(2026)

    X = {}
    for name, (tag, scene, lim) in CELLS.items():
        M = mat(tag, scene, lim)
        X[name] = M
        print("%-14s %-20s n=%d" % (name, tag, len(M)))

    def l2_of(M: np.ndarray) -> float:
        return float(np.linalg.norm((M.mean(0) - mu) / sd))

    point = {}
    for name, M in X.items():
        point[name] = {"l2": l2_of(M), "auc": half_auc_same(H, M, REPS)}
    print("\n=== 四格 ===")
    print("%-14s %7s %8s" % ("格", "|d|", "AUC"))
    for k, v in point.items():
        print("%-14s %7.3f %8.3f" % (k, v["l2"], v["auc"]))

    def inter_l2(c: dict) -> float:
        return (c["state_nofig"]["l2"] - c["state_base"]["l2"]) - \
               (c["chain_nofig"]["l2"] - c["chain_base"]["l2"])

    def inter_auc(c: dict) -> float:
        return (c["state_nofig"]["auc"] - c["state_base"]["auc"]) - \
               (c["chain_nofig"]["auc"] - c["chain_base"]["auc"])

    # bootstrap for |d|
    boots, bs, bc = [], [], []
    n = {k: len(v) for k, v in X.items()}
    for _ in range(B_L2):
        c = {}
        for k, M in X.items():
            idx = rng.integers(0, len(M), len(M))
            c[k] = {"l2": l2_of(M[idx])}
        boots.append(inter_l2(c))
        bs.append(c["state_nofig"]["l2"] - c["state_base"]["l2"])
        bc.append(c["chain_nofig"]["l2"] - c["chain_base"]["l2"])
    boots, bs, bc = map(np.array, (boots, bs, bc))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    slo, shi = np.percentile(bs, [2.5, 97.5])
    clo, chi = np.percentile(bc, [2.5, 97.5])

    # bootstrap for AUC (fewer reps)
    aboots, as_, ac = [], [], []
    for _ in range(B_AUC):
        c = {}
        for k, M in X.items():
            idx = rng.integers(0, len(M), len(M))
            c[k] = {"auc": half_auc_same(H, M[idx], REPS_IN)}
        aboots.append(inter_auc(c))
        as_.append(c["state_nofig"]["auc"] - c["state_base"]["auc"])
        ac.append(c["chain_nofig"]["auc"] - c["chain_base"]["auc"])
    aboots, as_, ac = map(np.array, (aboots, as_, ac))
    alo, ahi = np.percentile(aboots, [2.5, 97.5])
    aslo, ashi = np.percentile(as_, [2.5, 97.5])
    aclo, achi = np.percentile(ac, [2.5, 97.5])

    i_l2 = inter_l2(point)
    i_auc = inter_auc(point)
    ds = point["state_nofig"]["l2"] - point["state_base"]["l2"]
    dc = point["chain_nofig"]["l2"] - point["chain_base"]["l2"]

    print("\n=== 主效应与交互 ===")
    dsa = point["state_nofig"]["auc"] - point["state_base"]["auc"]
    dca = point["chain_nofig"]["auc"] - point["chain_base"]["auc"]
    print("nofig 在 state 上：Δ|d| = %+.3f CI[%+.3f,%+.3f]   ΔAUC = %+.3f CI[%+.3f,%+.3f]"
          % (ds, slo, shi, dsa, aslo, ashi))
    print("nofig 在 chain 上：Δ|d| = %+.3f CI[%+.3f,%+.3f]   ΔAUC = %+.3f CI[%+.3f,%+.3f]"
          % (dc, clo, chi, dca, aclo, achi))
    print("交互_|d|  = %+.3f   95%%CI [%+.3f, %+.3f]" % (i_l2, lo, hi))
    print("交互_AUC = %+.3f   95%%CI [%+.3f, %+.3f]" % (i_auc, alo, ahi))

    c1 = lo > 0 or hi < 0
    c2 = alo > 0 or ahi < 0
    c3 = ds < 0 and dc < 0
    print("\n判据(plans/266 §三)：C1 交互|d| CI不含0=%s | C2 交互AUC CI不含0=%s | C3 两骨架同向=%s(%s,%s)"
          % (c1, c2, c3, "%+.3f" % ds, "%+.3f" % dc))

    # 逐轴交互（仅描述）
    print("\n=== 七轴交互（描述用，不作判据）===")
    axes_int = {}
    for i, k in enumerate(AX):
        s = (X["state_nofig"][:, i].mean() - X["state_base"][:, i].mean()) - \
            (X["chain_nofig"][:, i].mean() - X["chain_base"][:, i].mean())
        axes_int[k] = round(float(s), 2)
    print(" ".join("%s=%+.2f" % (k, v) for k, v in axes_int.items()))

    OUT.write_text(json.dumps({"cells": {k: {"tag": CELLS[k][0], "n": n[k],
                                             "l2": round(v["l2"], 3), "auc": round(v["auc"], 3)}
                                       for k, v in point.items()},
                               "main_effect_state": {"d_l2": round(ds, 3), "ci_l2": [round(float(slo), 3), round(float(shi), 3)],
                                                     "d_auc": round(dsa, 3), "ci_auc": [round(float(aslo), 3), round(float(ashi), 3)]},
                               "main_effect_chain": {"d_l2": round(dc, 3), "ci_l2": [round(float(clo), 3), round(float(chi), 3)],
                                                     "d_auc": round(dca, 3), "ci_auc": [round(float(aclo), 3), round(float(achi), 3)]},
                               "interaction_l2": {"point": round(i_l2, 3), "ci": [round(float(lo), 3), round(float(hi), 3)]},
                               "interaction_auc": {"point": round(i_auc, 3), "ci": [round(float(alo), 3), round(float(ahi), 3)]},
                               "axes_interaction": axes_int,
                               "criteria": {"C1_l2_ci": bool(c1), "C2_auc_ci": bool(c2), "C3_same_sign": bool(c3)}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
