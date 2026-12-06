"""P96 最近邻距离比 r：不饱和的可分性仪器（预注册 `plans/371`）。

定义（标准化七轴空间，人类池均值/标准差做 z）：
  d_M = 机器窗口到最近人类窗口的欧氏距离
  d_H = 人类窗口到最近**异作者**人类窗口的距离
  r   = median(d_M) / median(d_H)

判据：H1 科幻 r∈[0.8,1.25] 且 网文 r>1.5 ⇒ 可用；H2 两者都<1.5 ⇒ 饱和弃用；H3 两者都≥1.5 ⇒ 过度报警弃用。

只用口径 B（同规则 765 字切窗）。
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

OUT = ROOT / "results" / "qq_knn_ratio.json"
POOL = ROOT / "results" / "pool_n19"
WIN = ROOT / "results" / "qq_human_win_feats.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
LEAN6 = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
GENRE = {"完美世界": "完美世界.txt", "道诡异仙": "道诡异仙.txt", "龙族": "龙族[1-3部全].txt"}


def read2(p: Path) -> str:
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def feats(segs) -> np.ndarray:
    return np.array([[B.feat(s)[k] for k in AX] for s in segs], float)


def nn_dist(X: np.ndarray, R: np.ndarray, chunk: int = 256) -> np.ndarray:
    out = []
    for i in range(0, len(X), chunk):
        blk = X[i:i + chunk]
        d = np.sqrt(((blk[:, None, :] - R[None, :, :]) ** 2).sum(-1))
        out.append(d.min(1))
    return np.concatenate(out)


def nn_dist_other(X: np.ndarray, idx: np.ndarray, chunk: int = 256) -> np.ndarray:
    """对每个点，到**其他作者**最近点的距离。"""
    out = np.empty(len(X))
    for i in range(0, len(X), chunk):
        blk = X[i:i + chunk]
        d = np.sqrt(((blk[:, None, :] - X[None, :, :]) ** 2).sum(-1))
        same = idx[i:i + chunk][:, None] == idx[None, :]
        d = np.where(same, np.inf, d)
        out[i:i + chunk] = d.min(1)
    return out


def machine_windows(tag: str) -> np.ndarray:
    rows = []
    for f in sorted((POOL / tag).glob("*.md")):
        for seg in windows(f.read_text(encoding="utf-8-sig")):
            ft = B.feat(seg)
            rows.append([ft[k] for k in AX])
            if len(rows) >= 400:
                return np.array(rows, float)
    return np.array(rows, float)


def measure(name: str, H: np.ndarray, idx: np.ndarray, M: np.ndarray,
            mu: np.ndarray, sd: np.ndarray) -> dict:
    Hz = (H - mu) / sd
    Mz = (M - mu) / sd
    dM = nn_dist(Mz, Hz)
    dH = nn_dist_other(Hz, idx)
    r = float(np.median(dM) / np.median(dH))
    q = lambda a, p: float(np.percentile(a, p))
    return {"name": name, "n_human": len(H), "n_machine": len(M),
            "dM_med": q(dM, 50), "dM_p90": q(dM, 90),
            "dH_med": q(dH, 50), "dH_p90": q(dH, 90),
            "r": r,
            "overlap": float(np.mean(dM <= q(dH, 75)))}


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    names = list(d)
    Hs = [np.array(d[a], float) for a in names]
    H = np.vstack(Hs)
    idx = np.concatenate([np.full(len(v), i) for i, v in enumerate(Hs)])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    print("科幻人类 %d 窗口（%s）；z 标准化参数：%s"
          % (len(H), "/".join(names), " ".join("%.1f" % x for x in mu)))

    Ms = [machine_windows(t) for t in LEAN6]
    Ms = [m for m in Ms if len(m)]
    print("机器 %d 批，共 %d 窗口" % (len(Ms), sum(len(m) for m in Ms)))
    Mall = np.vstack(Ms)
    sci = measure("科幻(抽样口径B)", H, idx, Mall, mu, sd)
    print("\n[科幻] dM中位 %.3f / dH中位 %.3f ⇒ r = %.3f   overlap %.2f"
          % (sci["dM_med"], sci["dH_med"], sci["r"], sci["overlap"]))

    # 网文：同样用科幻池的 z 参数（否则尺度不可比）；作者内异作者近邻在网文池内部算
    Gs, gnames = [], []
    for g, fn in GENRE.items():
        p = ROOT / "作品" / fn
        if not p.exists():
            continue
        segs = windows(read2(p))[:120]
        if segs:
            Gs.append(feats(segs))
            gnames.append(g)
    G = np.vstack(Gs)
    gidx = np.concatenate([np.full(len(v), i) for i, v in enumerate(Gs)])
    print("网文人类 %d 窗口（%s）" % (len(G), "/".join(gnames)))
    # r 的分子：机器到网文人类；分母：网文内部异作者近邻（用网文自己的 z 参数更公平，但也报科幻参数）
    gmu, gsd = G.mean(0), G.std(0, ddof=1)
    gen = measure("网文(自池z)", G, gidx, Mall, gmu, gsd)
    print("[网文] dM中位 %.3f / dH中位 %.3f ⇒ r = %.3f   overlap %.2f"
          % (gen["dM_med"], gen["dH_med"], gen["r"], gen["overlap"]))

    if 0.8 <= sci["r"] <= 1.25 and gen["r"] > 1.5:
        verdict = "H1 ✅ 仪器可用：能区分同分布与可辨两种情形"
    elif sci["r"] < 1.5 and gen["r"] < 1.5:
        verdict = "H2 ⚠️ 仪器饱和：网文也该 >1.5 却没超过 ⇒ 弃用"
    elif sci["r"] >= 1.5 and gen["r"] >= 1.5:
        verdict = "H3 ⚠️ 仪器过度报警：科幻本该不可辨却报警 ⇒ 弃用"
    else:
        verdict = "灰带：报数不下结论"
    print("\n判据：%s" % verdict)

    OUT.write_text(json.dumps({"science_fiction": sci, "webnovel": gen, "verdict": verdict,
                               "z_params": {"mu": mu.tolist(), "sd": sd.tolist()}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
