"""P103 修正版：块的**全局索引**必须对上（上一版每块都取了该作者前 120 个点）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import windows  # noqa: E402

OUT = ROOT / "results" / "qq_p_within_author.json"
WIN = ROOT / "results" / "qq_human_win_feats.json"
MC = ROOT / "results" / "qq_M_win_feats2.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
BLK = 120
BOOT = 1000


def dmat(X, Y):
    return np.sqrt(((X[:, None, :] - Y[None, :, :]) ** 2).sum(-1))


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    base = {a: np.array(v, float) for a, v in d.items()}
    raw = (ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt").read_bytes()
    for enc in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    base["刘慈欣"] = np.array([[B.feat(s)[k] for k in AX] for s in windows(txt)[:120]], float)

    # 全局堆叠 + 精确块索引
    parents, parts = [], []
    starts = {}
    off = 0
    for a, v in base.items():
        k = max(1, len(v) // BLK)
        starts[a] = []
        for i in range(k):
            seg = v[i * BLK:(i + 1) * BLK]
            if len(seg) < 60:
                continue
            starts[a].append((i, off, off + len(seg)))
            parents.append(np.full(len(seg), a))
            parts.append(seg)
            off += len(seg)
    H = np.vstack(parts)
    parent = np.concatenate(parents)
    print("总点 %d；块：%s" % (len(H), {a: len(v) for a, v in starts.items()}))

    mu, sd = H.mean(0), H.std(0, ddof=1)
    Z = (H - mu) / sd
    D = dmat(Z, Z)
    np.fill_diagonal(D, np.inf)
    Dx = np.where(parent[:, None] != parent[None, :], D, np.inf)   # 排除同父作者
    nn_raw = Dx.min(1)
    nn = np.sort(nn_raw)

    rng = np.random.default_rng(11)
    rows = []
    print("\n%-6s %-4s %5s %7s %-16s" % ("父作者", "块", "窗", "p", "95%CI"))
    for a, lst in starts.items():
        for i, lo, hi in lst:
            dv = Dx[lo:hi].min(1)
            p = np.searchsorted(nn, dv, side="right") / len(nn)
            bs = [float(np.median(rng.choice(p, len(p), True))) for _ in range(BOOT)]
            rows.append({"parent": a, "blk": i, "n": int(hi - lo),
                         "p": float(np.median(p)),
                         "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]})
            print("%-6s %-4d %5d %7.3f [%.3f, %.3f]"
                  % (a, i, hi - lo, rows[-1]["p"], rows[-1]["ci"][0], rows[-1]["ci"][1]))

    print("\n=== 每个父作者的块内离散度 ===")
    summ = {}
    for a in starts:
        rs = [r for r in rows if r["parent"] == a]
        ps = [r["p"] for r in rs]
        if len(ps) >= 2:
            summ[a] = {"k": len(ps), "mean": float(np.mean(ps)), "sd": float(np.std(ps, ddof=1)),
                       "min": float(min(ps)), "max": float(max(ps))}
            print("  %-4s 块数 %2d  均值 %.3f  SD %.3f  极差 %.3f  [%.3f, %.3f]"
                  % (a, len(ps), summ[a]["mean"], summ[a]["sd"], max(ps) - min(ps), min(ps), max(ps)))
        else:
            summ[a] = {"k": 1, "mean": float(ps[0]), "sd": None, "min": float(ps[0]), "max": float(ps[0])}
            print("  %-4s 块数  1  p = %.3f（❗无法估块内 SD）" % (a, ps[0]))

    M = json.loads(MC.read_text(encoding="utf-8"))
    bytag = {}
    for r in M:
        if r["scene"] == "s1":
            bytag.setdefault(r["tag"], []).append(r["x"])
    mp, mrows = [], []
    print("\n=== 机器（s1 四批，同一池）===")
    for tag, xs in sorted(bytag.items()):
        Zs = (np.array(xs, float) - mu) / sd
        dv = dmat(Zs, Z).min(1)
        p = np.searchsorted(nn, dv, side="right") / len(nn)
        bs = [float(np.median(rng.choice(p, len(p), True))) for _ in range(BOOT)]
        mp.append(float(np.median(p)))
        mrows.append({"tag": tag, "n": len(p), "p": float(np.median(p)),
                      "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]})
        print("  %-14s n=%3d p %.3f CI [%.3f, %.3f]"
              % (tag, len(p), mrows[-1]["p"], mrows[-1]["ci"][0], mrows[-1]["ci"][1]))

    mech = float(np.mean(mp))
    mech_lo = float(min(r["ci"][0] for r in mrows))
    blk_top = max(rows, key=lambda r: r["p"])
    blk_max = blk_top["p"]
    print("\n机器均值 %.3f（四批下界最小 %.3f）；块最大 %.3f（%s blk%d）"
          % (mech, mech_lo, blk_max, blk_top["parent"], blk_top["blk"]))
    if blk_max >= mech:
        vd = "X2 ❗ 人类带上界是作者粒度造成的"
    elif blk_top["ci"][1] < mech_lo:
        vd = "X1 ✅ 上界不是粒度造成的，机器仍在人类范围之外"
    else:
        vd = "X3 不确定"
    print("==> " + vd)

    OUT.write_text(json.dumps({"blocks": rows, "summary": summ, "machine": mrows,
                               "machine_mean": mech, "machine_ci_lo_min": mech_lo,
                               "block_max": blk_max, "verdict": vd}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
