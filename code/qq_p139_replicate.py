"""P139：quota45 的第二批复现检验（预注册判据 P2：ΔS7 ≤ −0.6，同 n=25）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
BATCHES = {"批1(p138)": ("p138_Cn", "p138_QC"), "批2(p139)": ("p139_Cn", "p139_QC")}
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_p139_replicate.json"
N = 25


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
    hb = {a: float(np.mean([disp(((H[a] - mu) / sd)[rng.choice(len(H[a]), N, False)])
                            for _ in range(5)])) for a in sorted(H)}
    band = max(hb.values())
    print("n=%d，人类带 %.3f｜锚 C %.2f C2 %.1f" % (N, band, mu[4], mu[3]))

    res = {"n": N, "band": round(band, 3), "batches": {}}
    print("\n批次        单元    S7      C     C2     ΔS7")
    for name, (cn, qc) in BATCHES.items():
        out = {}
        for tag in (cn, qc):
            fs = sorted((POOL / tag).glob("s1c*.md"))[:N]
            if len(fs) < N:
                print("  %s %s 窗不足（%d）" % (name, tag, len(fs)))
                out = None
                break
            V = []
            for p in fs:
                ft = B.feat(read(p))
                V.append([ft[k] for k in AX7])
            M = np.array(V, float)
            out[tag] = {"S7": disp((M - mu) / sd), "C": float(M[:, 4].mean()),
                        "C2": float(M[:, 3].mean())}
        if not out:
            continue
        a, b = out[cn], out[qc]
        d = b["S7"] - a["S7"]
        res["batches"][name] = {"Cn": {k: round(v, 3) for k, v in a.items()},
                                "QC": {k: round(v, 3) for k, v in b.items()},
                                "d7": round(d, 3)}
        print("  %-10s Cn  %6.3f %5.2f %6.1f" % (name, a["S7"], a["C"], a["C2"]))
        print("  %-10s QC  %6.3f %5.2f %6.1f   Δ7 %+.3f"
              % ("", b["S7"], b["C"], b["C2"], d))

    ds = [v["d7"] for v in res["batches"].values()]
    print("\n=== 判定 ===")
    if len(ds) >= 2 and all(x <= -0.6 for x in ds):
        v = "R1 ✅ 两批独立生成都达到 P2（ΔS7 %s）⇒ quota45 收窄效应可引用" % ds
    elif len(ds) >= 2 and all(x < 0 for x in ds):
        v = "R2 两批同向但幅度不足或不同（ΔS7 %s）⇒ 方向可信、幅度待定" % ds
    elif len(ds) < 2:
        v = "R3 批次数不足（%d）" % len(ds)
    else:
        v = "R4 ❗ 两批方向不一致（ΔS7 %s）⇒ 单批结论作废" % ds
    print("  " + v)
    res["verdict"] = v
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
