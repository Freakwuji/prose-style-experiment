"""P14：`|d|` 对离散度盲（`plans/265`）。纯本地，0 次生成调用。

Part 1  合成离散度：保均值缩放 k，看 AUC 怎么变（|d| 不变）。
Part 2  替代指标 m̄（逐样本马氏距离均值）在 18 批上与 |d| 比 ρ。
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
OUT = ROOT / "results" / "qq_dispersion.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REPS = 200
KS = [0.5, 0.75, 1.0, 1.5, 2.0, 3.0]

CAL18 = [  # (tag, scene, auc, source)
    ("a_p8_n2_high", 1, 0.667, "262"), ("a_p8_n1_high", 1, 0.743, "262"),
    ("a_p8_ninf_low", 1, 0.897, "262"), ("a_p8_n2_low", 1, 0.870, "263"),
    ("a_p8_n1_low", 1, 0.885, "263"), ("seam2_1", None, 0.822, "260"),
    ("seam2_1_nosim", None, 0.810, "260"), ("seam2_1_nosim7800", None, 0.783, "260"),
    ("seam2_1_sim12", None, 0.827, "260"), ("seam2_1_tight", None, 0.817, "260"),
    ("seam2_1_c2fill", None, 0.820, "260"), ("r51", 1, 0.930, "261"),
    ("bc_sent58", 2, 0.761, "264"), ("v_sk235s", 2, 0.760, "264"),
    ("v4e", 2, 0.796, "264"), ("bc_sent60e", 2, 0.841, "264"),
    ("bc_seam2_conn2", 2, 0.896, "264"), ("zero_seam2_conn2", 2, 0.903, "264"),
]


def mat(tag: str, scene: int | None = None, limit: int | None = None) -> np.ndarray:
    fs = sorted((POOL / tag).glob("*.md"))
    if scene is not None:
        fs = [p for p in fs if p.name.startswith("s%dc" % scene)]
    if limit:
        fs = fs[:limit]
    rows = []
    for p in fs:
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float)


def spearman(x, y) -> float:
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    rx -= rx.mean()
    ry -= ry.mean()
    return float(rx @ ry / (np.linalg.norm(rx) * np.linalg.norm(ry) + 1e-12))


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    cov = np.cov(H.T)
    inv = np.linalg.pinv(cov)

    # ---- Part 1 ----
    print("=== Part 1 合成离散度（保均值缩放 k，|d| 不变）===")
    M0 = mat("seam2_1")
    base_mean = M0.mean(0)
    l2_fixed = float(np.linalg.norm((base_mean - mu) / sd))
    print("基线 |d| = %.3f（所有 k 下数学上相同）" % l2_fixed)
    print("%6s %10s %10s" % ("k", "AUC", "AUC变化"))
    part1, a1 = [], None
    for k in KS:
        Mk = base_mean + k * (M0 - base_mean)
        auc = half_auc_same(H, Mk, REPS)
        if k == 1.0:
            a1 = auc
        part1.append({"k": k, "auc": round(auc, 3)})
        print("%6.2f %10.3f %10s" % (k, auc, "" if k == 1.0 else "%+.3f" % (auc - 1.0)))

    base_auc = next(p["auc"] for p in part1 if p["k"] == 1.0)
    dk = {p["k"]: p["auc"] - base_auc for p in part1}
    c1 = abs(dk[2.0]) >= 0.03 or abs(dk[0.5]) >= 0.03
    print("  k=0.5 Δ%+.3f  k=2.0 Δ%+.3f  k=3.0 Δ%+.3f" % (dk[0.5], dk[2.0], dk[3.0]))

    # ---- Part 2 ----
    print("\n=== Part 2 替代指标 m̄（逐样本马氏距离均值）on 18 批 ===")
    rows = []
    print("%-20s %3s %7s %8s %8s" % ("批次", "n", "|d|", "m̄", "AUC"))
    for tag, scene, auc, src in CAL18:
        M = mat(tag, scene)
        if len(M) == 0:
            print("  缺 %s" % tag)
            continue
        dv = (M.mean(0) - mu) / sd
        l2 = float(np.linalg.norm(dv))
        z = (M - mu) / sd
        dd = np.einsum("ij,jk,ik->i", z, np.linalg.pinv(np.cov(z.T)), z)
        mbar = float(np.mean(np.sqrt(np.maximum(dd, 0))))
        rows.append({"tag": tag, "scene": scene, "src": src, "n": len(M),
                     "l2": round(l2, 3), "mbar": round(mbar, 3), "auc": auc})
        print("%-20s %3d %7.3f %8.3f %8.3f" % (tag, len(M), l2, mbar, auc))

    rho_l2 = spearman([r["l2"] for r in rows], [r["auc"] for r in rows])
    rho_mb = spearman([r["mbar"] for r in rows], [r["auc"] for r in rows])
    print("\n18 批：ρ(|d|, AUC) = %+.3f   ρ(m̄, AUC) = %+.3f" % (rho_l2, rho_mb))
    c2 = rho_mb > rho_l2 and rho_mb >= 0.90
    c3 = abs(rho_mb - rho_l2) <= 0.05
    print("判据(plans/265 §三)：C1 离散度有实质影响=%s | C2 m̄更优且>=0.90=%s | C3 无差别=%s"
          % (c1, c2, c3))
    if c2:
        print("  ⇒ 改用 m̄（或并列报告）。")
    elif c3:
        print("  ⇒ 保持 |d|，但把离散度盲区写进限定。")
    else:
        print("  ⇒ 两者各有偏，需在结论里并列报告。")

    OUT.write_text(json.dumps({"ks": part1, "l2_fixed": round(l2_fixed, 3),
                               "rows": rows, "rho_l2": round(rho_l2, 3), "rho_mbar": round(rho_mb, 3),
                               "criteria": {"C1_dispersion_matters": bool(c1),
                                            "C2_mbar_better": bool(c2), "C3_no_diff": bool(c3)}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
