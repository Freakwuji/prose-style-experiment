"""P107：机器那团"宽"是批间还是批内？ICC 分解（预注册 `plans/393`）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

WIN = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
MC = ROOT / "results" / "qq_M_win_feats2.json"
OUT = ROOT / "results" / "qq_variance_decomp.json"
N = 120


def icc(groups):
    """逐轴 ICC（组间平方和/总平方和），返回逐轴值与均值。"""
    allp = np.vstack(groups)
    gm = allp.mean(0)
    ss_b = sum(len(g) * ((g.mean(0) - gm) ** 2) for g in groups)
    ss_t = ((allp - gm) ** 2).sum(0)
    per = np.where(ss_t > 0, ss_b / ss_t, 0.0)
    return per, float(per.mean())


def mean_pairwise(g):
    D = np.sqrt(((g[:, None, :] - g[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(g), 1)
    return float(D[iu].mean()), D


def centroid_dists(groups):
    cs = np.array([g.mean(0) for g in groups])
    D = np.sqrt(((cs[:, None, :] - cs[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(cs), 1)
    return D[iu]


def main() -> int:
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:N] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(N)], float)
    Hall = np.vstack(list(H.values()))
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    M = json.loads(MC.read_text(encoding="utf-8"))
    bat = {}
    for r in M:
        if r["scene"] == "s1":
            bat.setdefault(r["tag"], []).append(r["x"])

    Hg = [(H[a] - mu) / sd for a in ("何夕", "王晋康", "韩松", "刘慈欣")]
    Mg = [(np.array(xs, float) - mu) / sd for _, xs in sorted(bat.items())]
    names_h = ["何夕", "王晋康", "韩松", "刘慈欣"]
    names_m = sorted(bat)

    print("=== 人类（按作者分组）===")
    for nm, g in zip(names_h, Hg):
        w, _ = mean_pairwise(g)
        print("  %-4s n=%3d 类内平均两两 %.3f" % (nm, len(g), w))
    dh = centroid_dists(Hg)
    icc_h_per, icc_h = icc(Hg)
    print("  作者间质心距离：%s（中位 %.3f）" % (np.round(dh, 3).tolist(), np.median(dh)))
    print("  ICC(作者) = %.3f ｜ 逐轴 %s" % (icc_h, np.round(icc_h_per, 3).tolist()))

    print("\n=== 机器（按批分组）===")
    for nm, g in zip(names_m, Mg):
        w, _ = mean_pairwise(g)
        print("  %-14s n=%3d 类内平均两两 %.3f" % (nm, len(g), w))
    dm = centroid_dists(Mg)
    icc_m_per, icc_m = icc(Mg)
    print("  批间质心距离：%s（中位 %.3f）" % (np.round(dm, 3).tolist(), np.median(dm)))
    print("  ICC(批) = %.3f ｜ 逐轴 %s" % (icc_m, np.round(icc_m_per, 3).tolist()))

    # 同配方 vs 跨配方（分层）
    print("\n=== 分层：同配方 vs 跨配方 ===")
    if "lean6_b2_200" in bat and "lean6_b3_200" in bat:
        i, j = names_m.index("lean6_b2_200"), names_m.index("lean6_b3_200")
        print("  同配方 lean6_b2 vs b3 质心距离 %.3f" % np.linalg.norm(Mg[i].mean(0) - Mg[j].mean(0)))
    if "p64L_200" in bat and "p72L_200" in bat:
        i, j = names_m.index("p64L_200"), names_m.index("p72L_200")
        print("  p64L vs p72L（规模不同，近似跨配方）质心距离 %.3f"
              % np.linalg.norm(Mg[i].mean(0) - Mg[j].mean(0)))

    print("\n=== 判据 ===")
    print("机器 ICC(批) %.3f ｜ 人类 ICC(作者) %.3f" % (icc_m, icc_h))
    if icc_m >= icc_h:
        v1 = "V1 ✅ 机器宽度与人类作者内作品差异同构"
    else:
        v1 = "V2 ❗ 机器宽度主要来自批内 ⇒ 同质高方差"
    print(v1)
    if np.median(dm) > np.median(dh):
        print("V3 ❗ 机器批间质心距离中位 %.3f > 人类作者间中位 %.3f ⇒ 「机器=一位作者」作废"
              % (np.median(dm), np.median(dh)))
    else:
        print("V3 未触发：机器批间中位 %.3f ≤ 人类作者间中位 %.3f" % (np.median(dm), np.median(dh)))

    OUT.write_text(json.dumps({
        "human": {nm: {"n": len(g), "within": mean_pairwise(g)[0]} for nm, g in zip(names_h, Hg)},
        "machine": {nm: {"n": len(g), "within": mean_pairwise(g)[0]} for nm, g in zip(names_m, Mg)},
        "centroid_human": dh.tolist(), "centroid_machine": dm.tolist(),
        "icc_human": icc_h, "icc_machine": icc_m,
        "icc_human_per_axis": icc_h_per.tolist(), "icc_machine_per_axis": icc_m_per.tolist(),
        "verdict": v1}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
