"""P142：nosim 的配对 A/B（同 seed、同骨架、同场景，只差 nosim 键）。

配对：p140_L6{a,b,c}（lean6）vs p138_Cn/p139_Cn/p128_C（lean6+nosim），seed 分别为 96001/99201/93001。
主分析用共同支持的 **n=17**（纪律 ㉑ 固定 n），次分析用各自支持的 n。
判据（`plans/437`）：每对 ΔS7 > 0.85（2×批间 SD 0.426）。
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
PAIRS = [("A(93001)", "p140_L6c", "p128_C"),
         ("B(96001)", "p140_L6a", "p138_Cn"),
         ("C(99201)", "p140_L6b", "p139_Cn"),
         ("D(101201)", "p141_L6d", "p141_Nd")]
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_nosim_ab.json"
NOISE = 0.426
GATE = 2 * NOISE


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

    files = {}
    for _, a, b in PAIRS:
        for t in (a, b):
            files[t] = sorted((POOL / t).glob("s1c*.md"))
    for t, fs in files.items():
        print("%-10s %d 篇" % (t, len(fs)))

    def S7(tag, n):
        V = []
        for p in files[tag][:n]:
            ft = B.feat(read(p))
            V.append([ft[k] for k in AX7])
        M = np.array(V, float)
        return disp((M - mu) / sd), float(M[:, 4].mean())

    rng = np.random.default_rng(20261207)
    out = {"noise_sd": NOISE, "gate": GATE, "pairs": {}}
    for nlab, mode in (("n17", 17), ("own", 0)):
        print("\n===== %s =====" % ("共同 n=17" if mode else "各自 n"))
        hb = {a: float(np.mean([disp(((H[a] - mu) / sd)[rng.choice(len(H[a]), mode or 17, False)])
                                for _ in range(5)])) for a in sorted(H)}
        band = max(hb.values())
        print("人类带 %.3f" % band)
        ds = []
        for name, ln, nn in PAIRS:
            n = mode or min(len(files[ln]), len(files[nn]))
            sa, ca = S7(ln, n)
            sb, cb = S7(nn, n)
            d = sb - sa
            ds.append(d)
            print("  %-10s n=%2d  lean6 %.3f（C %.2f）  +nosim %.3f（C %.2f）  ΔS7 %+.3f  %s"
                  % (name, n, sa, ca, sb, cb, d, "✅>门槛" if d <= -GATE else "❌"))
            if mode:
                out["pairs"][name] = {"n": n, "lean6": round(sa, 3), "nosim": round(sb, 3),
                                      "d7": round(d, 3), "C_lean6": round(ca, 2), "C_nosim": round(cb, 2),
                                      "in_band_nosim": bool(sb <= band)}
        if mode:
            out["band_at_n17"] = round(band, 3)
            out["d7_all"] = [round(x, 3) for x in ds]
            out["mean_d7"] = round(float(np.mean(ds)), 3)
            out["sd_d7"] = round(float(np.std(ds, ddof=1)), 3)
            v = ("R1 ✅ 三对全过 0.85 门槛（Δ %s，均值 %.3f）⇒ nosim 可引用" % (out["d7_all"], np.mean(ds))
                 if all(x <= -GATE for x in ds) else
                 ("R2 三对同向但幅度不稳（Δ %s，均值 %.3f，SD %.3f）⇒ 方向可信、幅度区间 %s"
                  % (out["d7_all"], np.mean(ds), np.std(ds, ddof=1),
                     "[%.2f, %.2f]" % (min(ds), max(ds))))
                 if all(x < 0 for x in ds) else
                 "R4 ❗ 方向不一致（Δ %s）⇒ nosim 不可引用" % out["d7_all"])
            out["verdict"] = v
            print("\n  " + v)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

