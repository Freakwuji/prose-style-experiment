"""P106 修正版：5 类自认率，但**机器按单批判别**（混合四批会人为降低自认率）。

旧版错误：把 478 窗混成"第五位作者"再抽 120，等于让机器带四种配置的异质性，
而人类每位是一套语料 ⇒ 不公平比较。本版对每个机器批单独当第五类。
bootstrap 也在类内重采样后重建距离矩阵（旧版 CI 与点估计矛盾，已弃）。
"""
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
OUT = ROOT / "results" / "qq_confusion5.json"
N = 120
BOOT = 300


def rates(P, cats, k):
    D = np.sqrt(((P[:, None, :] - P[None, :, :]) ** 2).sum(-1))
    np.fill_diagonal(D, np.inf)
    pred = cats[np.argmin(D, axis=1)]
    r1 = {i: float((pred[cats == i] == i).mean()) for i in range(k)}
    cs = np.array([P[cats == i].mean(0) for i in range(k)])
    r2 = {}
    for i in range(k):
        pts = P[cats == i]
        dd = ((pts[:, None, :] - cs[None, :, :]) ** 2).sum(-1)
        r2[i] = float((np.argmin(dd, 1) == i).mean())
    return r1, r2, pred


def main() -> int:
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    human = {a: np.array(v, float)[:N] for a, v in hum.items()}
    human["刘慈欣"] = np.array([liu[str(i)] for i in range(N)], float)
    hnames = ["何夕", "王晋康", "韩松", "刘慈欣"]

    M = json.loads(MC.read_text(encoding="utf-8"))
    batches = {}
    for r in M:
        if r["scene"] == "s1":
            batches.setdefault(r["tag"], []).append(r["x"])

    Hall = np.vstack([human[a] for a in hnames])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    H = {a: (human[a] - mu) / sd for a in hnames}
    rng = np.random.default_rng(7)

    # 人类基线（4 类）
    P4 = np.vstack([H[a] for a in hnames])
    c4 = np.concatenate([np.full(N, i) for i in range(4)])
    r1h, r2h, _ = rates(P4, c4, 4)
    print("=== 人类 4 类基线 ===")
    for i, a in enumerate(hnames):
        print("  %-4s 1NN %.3f 质心 %.3f" % (a, r1h[i], r2h[i]))

    results = {}
    print("\n=== 机器：每批单独当第五类（n=120 抽样 ×20，报均值与范围）===")
    for tag, xs in sorted(batches.items()):
        X = np.array(xs, float)
        X = (X - mu) / sd
        v1, v2, v3 = [], [], []
        for _ in range(20):
            sub = X[rng.choice(len(X), N, replace=True)]
            P5 = np.vstack([P4, sub])
            c5 = np.concatenate([c4, np.full(N, 4)])
            a1, a2, _ = rates(P5, c5, 5)
            v1.append(a1[4]); v2.append(a2[4])
        # 人类 1NN 带（同一次抽样下重算，避免漂移）
        results[tag] = {"n_avail": len(X), "self_1nn": float(np.mean(v1)),
                        "self_1nn_range": [float(min(v1)), float(max(v1))],
                        "self_centroid": float(np.mean(v2)),
                        "self_centroid_range": [float(min(v2)), float(max(v2))]}
        print("  %-14s 1NN %.3f [%.3f,%.3f] ｜ 质心 %.3f [%.3f,%.3f]"
              % (tag, results[tag]["self_1nn"], min(v1), max(v1),
                 results[tag]["self_centroid"], min(v2), max(v2)))

    # 单次代表性混淆矩阵（用第一批的确定性全量）
    tag0 = sorted(batches)[0]
    X0 = (np.array(batches[tag0], float) - mu) / sd
    X0 = X0[rng.choice(len(X0), N, replace=False)]
    P5 = np.vstack([P4, X0])
    c5 = np.concatenate([c4, np.full(N, 4)])
    a1, a2, pred = rates(P5, c5, 5)
    names5 = hnames + ["机器(%s)" % tag0]
    print("\n=== 混淆矩阵（%s，行=真实，列=被判为）===" % tag0)
    print("        " + " ".join("%-10s" % k for k in names5))
    mat = np.zeros((5, 5), int)
    for t, p in zip(c5, pred):
        mat[t, p] += 1
    for i, k in enumerate(names5):
        print("  %-10s" % k + " ".join("%-10d" % mat[i, j] for j in range(5)))
    absorbed = {names5[j]: int(mat[4, j]) for j in range(4)}
    print("机器窗被吸收：%s（自身 %d/%d）" % (absorbed, mat[4, 4], N))

    hmax = max(r1h.values()); hmin = min(r1h.values())
    mvals = [v["self_1nn"] for v in results.values()]
    print("\n人类 1NN 带 [%.3f, %.3f]；机器各批 %s" % (hmin, hmax, ["%.3f" % v for v in mvals]))
    if all(hmin <= v <= hmax for v in mvals):
        vd = "W1 ✅ 每批机器自认率都落在人类带内"
    elif all(v > hmax for v in mvals):
        vd = "W2 ❗ 每批都高于人类上限 ⇒ 机器自成一堆"
    elif any(v < hmin for v in mvals):
        vd = "W3 ❗ 至少一批低于人类下限 ⇒ 被吸收"
    else:
        vd = "W4 部分批在带内、部分在外"
    print("==> " + vd)

    OUT.write_text(json.dumps({"human": {a: {"1nn": r1h[i], "centroid": r2h[i]} for i, a in enumerate(hnames)},
                               "human_band_1nn": [hmin, hmax], "machine_batches": results,
                               "confusion_example": {"tag": tag0, "names": names5,
                                                     "matrix": mat.tolist(), "absorbed": absorbed},
                               "verdict": vd}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
