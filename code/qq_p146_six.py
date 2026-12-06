"""P146：6 对 × n=40 的 nosim 配对判定（预注册 `plans/442`）。

判定：S1 = 合并 ΔS7 的 95% 自助 CI 不含 0；S2 = ≥5/6 对同号；S3 = 幅度与 CI 方向。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as HB  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = [("A", "p140_L6c", "p128_C", 93001),
         ("B", "p140_L6a", "p138_Cn", 96001),
         ("C", "p140_L6b", "p139_Cn", 99201),
         ("D", "p141_L6d", "p141_Nd", 101201),
         ("E", "p142_L6e", "p142_Ne", 110501),
         ("F", "p142_L6f", "p142_Nf", 112701)]
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
OUT = ROOT / "results" / "qq_p146_six.json"
N = 40
NBOOT = 2000
NPOOL = 4000


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def disp(Z):
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    return float(D[iu].mean())


def main() -> int:
    hum = json.loads((ROOT / "results" / "qq_human_win_feats.json").read_text(encoding="utf-8"))
    liu = json.loads((ROOT / "results" / "qq_liu_win_feats.json").read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    rng = np.random.default_rng(20261207)
    hb = {a: float(np.mean([disp(((H[a] - mu) / sd)[rng.choice(len(H[a]), N, False)])
                            for _ in range(10)])) for a in sorted(H)}
    band = max(hb.values())
    print("人类带 @n=%d = %.3f（%s）" % (N, band, {k: round(v, 2) for k, v in hb.items()}))

    Zs = {}
    for name, ln, nn, seed in PAIRS:
        for tag in (ln, nn):
            fs = sorted((POOL / tag).glob("s1c*.md"))[:N]
            if len(fs) < N:
                print("❌ %s 只有 %d 篇" % (tag, len(fs)))
                return 1
            V = []
            for p in fs:
                ft = HB.feat(read(p))
                V.append([ft[k] for k in AX7])
            Zs[tag] = (np.array(V, float) - mu) / sd

    res = {"n": N, "band": round(band, 3), "pairs": {}}
    print("\n配对  seed    lean6(C)        +nosim(C)       ΔS7    95% CI            含0")
    ds = []
    for name, ln, nn, seed in PAIRS:
        Za, Zb = Zs[ln], Zs[nn]
        sa, sb = disp(Za), disp(Zb)
        d = sb - sa
        ds.append(d)
        bs = np.array([disp(Zb[rng.integers(0, N, N)]) - disp(Za[rng.integers(0, N, N)])
                       for _ in range(NBOOT)])
        lo, hi = np.percentile(bs, [2.5, 97.5])
        has0 = lo <= 0 <= hi
        ca = float(((Za * sd + mu)[:, 4]).mean()); cb = float(((Zb * sd + mu)[:, 4]).mean())
        res["pairs"][name] = {"lean6": round(sa, 3), "nosim": round(sb, 3), "d7": round(d, 3),
                              "ci": [round(float(lo), 3), round(float(hi), 3)],
                              "C_lean6": round(ca, 2), "C_nosim": round(cb, 2)}
        print("  %s  %d  %.3f(%.2f)  %.3f(%.2f)  %+.3f  [%+.3f,%+.3f]  %s"
              % (name, seed, sa, ca, sb, cb, d, lo, hi, "是" if has0 else "**否**"))

    ds = np.array(ds)
    means = np.empty(NPOOL)
    for i in range(NPOOL):
        vals = []
        for name, ln, nn, _ in PAIRS:
            Za, Zb = Zs[ln], Zs[nn]
            vals.append(disp(Zb[rng.integers(0, N, N)]) - disp(Za[rng.integers(0, N, N)]))
        means[i] = float(np.mean(vals))
    lo, hi = np.percentile(means, [2.5, 97.5])
    point = float(ds.mean())
    half = float((hi - lo) / 2)
    print("\n合并 ΔS7 = %+.3f，95%% CI [%+.3f, %+.3f]，半宽 %.3f" % (point, lo, hi, half))
    print("同号对数 = %d/6（正）" % int((ds > 0).sum()))

    s1 = not (lo <= 0 <= hi)
    s2 = int((ds > 0).sum()) >= 5 or int((ds < 0).sum()) >= 5
    res.update({"band": round(band, 3), "mean_d7": round(point, 3),
                "ci": [round(float(lo), 3), round(float(hi), 3)], "half_width": round(half, 3),
                "n_positive": int((ds > 0).sum()), "S1_ci_excludes_0": bool(s1),
                "S2_consistent_sign": bool(s2)})
    if s1 and point < 0:
        verdict = "S1+S3 ✅：nosim 收窄，%+.3f（CI 上界 %+.3f < 0）" % (point, hi)
    elif s1 and point > 0:
        verdict = "S1 ✅ 但方向为正：nosim 变宽，%+.3f（CI 下界 %+.3f > 0）" % (point, lo)
    else:
        verdict = "无可检出效应（CI 含 0，半宽 %.3f）⇒ 按预注册结案，不再追加批次" % half
    print("\n==> " + verdict)
    res["verdict"] = verdict
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
