"""P96b **把 r 的判据校准到人类自身**（`plans/372`，事后校准，非预注册）。

`plans/371` 把"同分布"的门定在 r ≤ 1.25 —— 那个数是拍的，没有依据。
本脚本用人类作者自身当"伪机器"，得到人类自己的 r 带，再看机器 r 落在带的哪里。

定义（标准化七轴，本池均值/标准差做 z）：
  对作者 A：
    num_A = median_{x∈A} min_{y∈others} d(x,y)          # 像"A 去靠别人"
    den_A = median_{y∈others} min_{z∈others, 作者(z)≠作者(y)} d(y,z)
    r_A   = num_A / den_A
  机器：
    r_M   = median_{x∈M} min_{y∈H} d(x,y) / den_all
  其中 den_all = median_{y∈H} min_{z∈H, 作者(z)≠作者(y)} d(y,z)

含义：r ≈ 1 ⇒ 它与人类彼此的距离相当（"同分布"）；r 越大越可辨。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_knn_ratio import GENRE, LEAN6, feats, machine_windows, read2  # noqa: E402
from qq_human_band import windows  # noqa: E402

OUT = ROOT / "results" / "qq_knn_band.json"
WIN = ROOT / "results" / "qq_human_win_feats.json"


def dmat(X: np.ndarray, Y: np.ndarray) -> np.ndarray:
    return np.sqrt(((X[:, None, :] - Y[None, :, :]) ** 2).sum(-1))


def cross_den(Z: np.ndarray, idx: np.ndarray, mask: np.ndarray) -> float:
    """在 mask 选中的点里，到「异作者」最近点的中位距离。"""
    Zm, im = Z[mask], idx[mask]
    D = dmat(Zm, Zm)
    same = im[:, None] == im[None, :]
    D = np.where(same, np.inf, D)
    return float(np.median(D.min(1)))


def analyse(name: str, byg: dict, M: np.ndarray) -> dict:
    names = list(byg)
    H = np.vstack([byg[a] for a in names])
    idx = np.concatenate([np.full(len(byg[a]), i) for i, a in enumerate(names)])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    Z = (H - mu) / sd
    Mz = (M - mu) / sd

    allmask = np.ones(len(Z), bool)
    den_all = cross_den(Z, idx, allmask)
    num_m = float(np.median(dmat(Mz, Z).min(1)))
    r_m = num_m / den_all

    band = {}
    for i, a in enumerate(names):
        A = Z[idx == i]
        R = Z[idx != i]
        num = float(np.median(dmat(A, R).min(1)))
        den = cross_den(Z, idx, idx != i)
        band[a] = {"num": num, "den": den, "r": num / den}

    lo = min(v["r"] for v in band.values())
    hi = max(v["r"] for v in band.values())
    print("=== %s ===" % name)
    for a, v in band.items():
        print("  %-8s num %.3f den %.3f ⇒ r %.3f" % (a, v["num"], v["den"], v["r"]))
    print("  人类 r 带 = [%.3f, %.3f]" % (lo, hi))
    print("  机器 r = %.3f  ⇒ %s（比最接近的人类作者高 %.0f%%）"
          % (r_m, "带内" if lo <= r_m <= hi else "带外", 100 * (r_m / min(v["r"] for v in band.values()) - 1)))
    return {"band": band, "lo": lo, "hi": hi, "machine_r": r_m, "inside": bool(lo <= r_m <= hi)}


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    sci = {a: np.array(v, float) for a, v in d.items()}
    Ms = [m for m in (machine_windows(t) for t in LEAN6) if len(m)]
    Mall = np.vstack(Ms)
    print("机器 %d 窗口；科幻人类 %d；网文人类现算\n" % (len(Mall), sum(len(v) for v in sci.values())))

    r1 = analyse("科幻（同质，困难案例）", sci, Mall)

    gs, gn = [], []
    for g, fn in GENRE.items():
        p = ROOT / "作品" / fn
        if p.exists():
            segs = windows(read2(p))[:120]
            if segs:
                gs.append(feats(segs))
                gn.append(g)
    r2 = analyse("网文（异构）", dict(zip(gn, gs)), Mall)

    print("\n=== 判读 ===")
    print("人类自身 r 若 ≈1.00 ⇒ 定义自洽（校准成立）")
    print("机器：科幻 %.2f（%s）/ 网文 %.2f（%s）"
          % (r1["machine_r"], "带内" if r1["inside"] else "带外",
             r2["machine_r"], "带内" if r2["inside"] else "带外"))
    OUT.write_text(json.dumps({"science_fiction": r1, "webnovel": r2},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
