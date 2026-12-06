"""P97 对称版 r（统一分母 den_all）+ bootstrap CI（预注册 `plans/373`）。

对称定义（标准化七轴，人类池均值/标准差）：
  den_all = median over 所有人类点 y 的 min_{z: 作者(z)≠作者(y)} d(y,z)   # 全体共用
  r_A     = median_{x∈A} min_{y∉A} d(x,y) / den_all
  r_M     = median_{x∈M} min_{y∈H} d(x,y) / den_all

判据：S1 r_M 的 95%CI 完全落在 [min r_A, max r_A] 内 ⇒ 带内可恢复；
      S2 r_M 的 95%CI 完全在 max r_A 之上 ⇒ 维持降级；
      S3 CI 跨边界 ⇒ 不下结论。

机器窗口特征缓存到 results/qq_M_win_feats.json（避免每次重算）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import windows  # noqa: E402
from qq_knn_ratio import LEAN6  # noqa: E402

OUT = ROOT / "results" / "qq_knn_sym.json"
MCACHE = ROOT / "results" / "qq_M_win_feats.json"
WIN = ROOT / "results" / "qq_human_win_feats.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
BOOT = 1000


def machine_feats() -> np.ndarray:
    if MCACHE.exists():
        d = json.loads(MCACHE.read_text(encoding="utf-8"))
        print("机器特征读缓存：%d 窗口" % len(d["x"]))
        return np.array(d["x"], float)
    rows = []
    for t in LEAN6:
        for f in sorted((POOL / t).glob("*.md")):
            for seg in windows(f.read_text(encoding="utf-8-sig")):
                ft = B.feat(seg)
                rows.append([ft[k] for k in AX])
    M = np.array(rows, float)
    MCACHE.write_text(json.dumps({"tags": LEAN6, "x": M.tolist()}, ensure_ascii=False),
                      encoding="utf-8")
    print("机器特征已算并缓存：%d 窗口" % len(M))
    return M


def dmat(X: np.ndarray, Y: np.ndarray) -> np.ndarray:
    return np.sqrt(((X[:, None, :] - Y[None, :, :]) ** 2).sum(-1))


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    names = list(d)
    Hs = [np.array(d[a], float) for a in names]
    H = np.vstack(Hs)
    idx = np.concatenate([np.full(len(v), i) for i, v in enumerate(Hs)])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    Z = (H - mu) / sd
    M = machine_feats()
    if MCACHE.exists():
        Mz = (M - mu) / sd
    else:
        Mz = (M - mu) / sd

    D = dmat(Z, Z)
    np.fill_diagonal(D, np.inf)
    same = idx[:, None] == idx[None, :]
    Dx = np.where(same, np.inf, D)          # 只保留异作者
    nn_h = Dx.min(1)
    den_all = float(np.median(nn_h))

    num_M = float(np.median(dmat(Mz, Z).min(1)))
    rM = num_M / den_all
    bands = {}
    for i, a in enumerate(names):
        A = Z[idx == i]
        R = Z[idx != i]
        num = float(np.median(dmat(A, R).min(1)))
        bands[a] = {"num": num, "r": num / den_all}
    lo = min(v["r"] for v in bands.values())
    hi = max(v["r"] for v in bands.values())

    # bootstrap（对"逐点最近邻距离"的分布重采样；不重建距离矩阵，快且等价于条件自举）
    rng = np.random.default_rng(97)
    dM_all = dmat(Mz, Z).min(1)
    dA_all = {}
    for i, a in enumerate(names):
        A = Z[idx == i]
        dA_all[a] = dmat(A, Z[idx != i]).min(1)

    def boot_ratio(nums: dict, den: np.ndarray, n_boot: int = BOOT):
        out = {k: [] for k in nums}
        out["__den__"] = []
        for _ in range(n_boot):
            db = float(np.median(rng.choice(den, len(den), replace=True)))
            if db <= 0:
                continue
            out["__den__"].append(db)
            for k, v in nums.items():
                nb = float(np.median(rng.choice(v, len(v), replace=True)))
                out[k].append(nb / db)
        return out

    bs = boot_ratio({"M": dM_all, **dA_all}, nn_h)
    ciM = (float(np.percentile(bs["M"], 2.5)), float(np.percentile(bs["M"], 97.5)))
    ciA = {a: (float(np.percentile(bs[a], 2.5)), float(np.percentile(bs[a], 97.5)))
           for a in names if bs[a]}
    lo_ci = min(v[0] for v in ciA.values()) if ciA else lo
    hi_ci = max(v[1] for v in ciA.values()) if ciA else hi

    print("\n=== 对称版 r（分母 den_all = %.3f）===" % den_all)
    for a, v in bands.items():
        print("  %-4s num %.3f ⇒ r %.3f  CI %s" % (a, v["num"], v["r"], ciA.get(a)))
    print("  人类带 = [%.3f, %.3f]（CI 上界 %.3f）" % (lo, hi, hi_ci))
    print("  机器   num %.3f ⇒ r %.3f  CI [%.3f, %.3f]" % (num_M, rM, ciM[0], ciM[1]))

    if ciM[0] >= lo and ciM[1] <= hi:
        verdict = "S1 ✅ 对称尺度下机器与人类同带 ⇒『带内』可恢复"
    elif ciM[0] > hi:
        verdict = "S2 ❗机器比任何人类作者都更可分 ⇒ 维持 plans/372 降级表述"
    else:
        verdict = "S3 不确定（CI 跨边界）⇒ 不下结论，只报区间"
    print("\n判据：%s" % verdict)
    print("（人类带上界 CI %.3f vs 机器下界 CI %.3f ⇒ %s）"
          % (hi_ci, ciM[0], "不重叠" if ciM[0] > hi_ci else "重叠"))

    OUT.write_text(json.dumps({"den_all": den_all, "bands": bands, "lo": lo, "hi": hi,
                               "hi_ci": hi_ci, "machine": {"num": num_M, "r": rM, "ci": ciM},
                               "band_ci": ciA, "verdict": verdict, "boot": BOOT},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
