"""P140：S7 的批间噪声（同配方、同 n、不同 seed）。

p128_C / p138_Cn / p139_Cn 都是 `lean6+nosim`、骨架 state、场景 s1、deepseek-flash，仅 seed0 不同。
用三者共同支持的 n 算 S7，给出批间 SD —— 这是判定任何"收窄效应"的噪声底。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
SAME = ["p128_C", "p138_Cn", "p139_Cn"]
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_s7_noise.json"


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
    hum = json.loads(WINF.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    rng = np.random.default_rng(20261207)

    files = {t: sorted((POOL / t).glob("s1c*.md")) for t in SAME}
    for t in SAME:
        print("%-10s %d 篇" % (t, len(files[t])))
    n = min(min(len(v) for v in files.values()), 20)
    print("\nn = %d（共同支持，取最小）" % n)

    hb = {a: float(np.mean([disp(((H[a] - mu) / sd)[rng.choice(len(H[a]), n, False)])
                            for _ in range(5)])) for a in sorted(H)}
    band = max(hb.values())
    print("人类带 @n=%d = %.3f" % (n, band))

    vals, res = [], {"n": n, "band": round(band, 3), "pools": {}}
    print("\n池         S7      C     C2")
    for t in SAME:
        V = []
        for p in files[t][:n]:
            ft = B.feat(read(p))
            V.append([ft[k] for k in AX7])
        M = np.array(V, float)
        s = disp((M - mu) / sd)
        vals.append(s)
        res["pools"][t] = {"S7": round(s, 3), "C": round(float(M[:, 4].mean()), 2),
                           "C2": round(float(M[:, 3].mean()), 1)}
        print("  %-10s %6.3f %5.2f %6.1f" % (t, s, M[:, 4].mean(), M[:, 3].mean()))

    vals = np.array(vals)
    sd_b = float(vals.std(ddof=1))
    rng_b = float(vals.max() - vals.min())
    print("\n批间：均值 %.3f｜SD %.3f｜极差 %.3f｜相对人类带高出 %.3f（均值 %.3f）"
          % (vals.mean(), sd_b, rng_b, vals.mean() - band, band))
    print("\n=== 对既有结论的冲击 ===")
    for name, eff in (("P128 nosim 试点", 1.086), ("P129 档案 nosim", 0.680),
                      ("P138 quota45 批1", 0.836), ("P139 quota45 批2", 0.305)):
        z = eff / sd_b if sd_b > 0 else float("inf")
        verdict = "可辨" if z >= 2 else ("临界" if z >= 1 else "不可辨")
        print("  %-18s 效应 %.3f ⇒ %.2f×批间SD ⇒ %s" % (name, eff, z, verdict))

    res["sd_between"] = round(sd_b, 3)
    res["range_between"] = round(rng_b, 3)
    res["note"] = "同配方(lean6+nosim)三个独立生成批次的 S7 分散度即噪声底"
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
