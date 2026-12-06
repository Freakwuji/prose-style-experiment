"""P138 组合杠杆分析（预注册 `plans/434`）：nosim × quota45 × nohead，n 取最小单元规模。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
CELLS = {"p138_Cn": "lean6+nosim", "p138_QC": "lean6+nosim+quota45",
         "p138_QCN": "lean6+nosim+quota45+nohead"}
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_p138_combo.json"
DRAWS = 5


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
    files = {c: sorted((POOL / c).glob("s1c*.md")) for c in CELLS}
    for c in CELLS:
        print("%-10s %-30s %d 篇" % (c, CELLS[c], len(files[c])))
    n = min(min(len(v) for v in files.values()), 25)
    print("\nn = %d" % n)

    hum = json.loads(WINF.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    rng = np.random.default_rng(20261207)
    hb = {}
    for a in sorted(H):
        Z = (H[a] - mu) / sd
        hb[a] = float(np.mean([disp(Z[rng.choice(len(Z), n, False)]) for _ in range(DRAWS)]))
    band = max(hb.values())
    print("人类带 @n=%d：%s ⇒ %.3f" % (n, {k: round(v, 2) for k, v in hb.items()}, band))
    print("人类锚：C %.2f  C2 %.1f  S1 %.1f" % (mu[4], mu[3], mu[2]))

    res = {"n": n, "band": round(band, 3), "cells": {}}
    print("\n单元       配方                             S7      C     C2     S1   距带")
    for c, d in CELLS.items():
        V = []
        for p in files[c][:n]:
            ft = B.feat(read(p))
            V.append([ft[k] for k in AX7])
        M = np.array(V, float)
        s = disp((M - mu) / sd)
        res["cells"][c] = {"desc": d, "n": n, "S7": round(s, 3),
                           "C": round(float(M[:, 4].mean()), 2),
                           "C2": round(float(M[:, 3].mean()), 1),
                           "S1": round(float(M[:, 2].mean()), 1)}
        print("  %-10s %-30s %6.3f %5.2f %6.1f %6.1f %+6.3f"
              % (c, d, s, M[:, 4].mean(), M[:, 3].mean(), M[:, 2].mean(), s - band))

    base = res["cells"]["p138_Cn"]["S7"]
    print("\n相对 Cn（ΔS7 负=更紧）")
    for c in ("p138_QC", "p138_QCN"):
        v = res["cells"][c]
        d = v["S7"] - base
        v["d7"] = round(d, 3)
        print("  %-10s ΔS7 %+.3f  C2 %6.1f（+%.1f）%s"
              % (c, d, v["C2"], v["C2"] - res["cells"]["p138_Cn"]["C2"],
                 "  P2收窄✅" if d <= -0.6 else ""))
    best = min(res["cells"].values(), key=lambda v: v["S7"])
    p1 = [c for c, v in res["cells"].items() if v["S7"] <= band]
    p2 = [c for c in ("p138_QC", "p138_QCN") if res["cells"][c]["d7"] <= -0.6]
    verdict = ("P1 进带：%s" % p1 if p1 else
               "P2 收窄：%s" % p2 if p2 else
               "P3 无效（|ΔS7| < 0.3 或未达 −0.6）")
    res["verdict"] = verdict
    print("\n最低 S7 = %.3f（%s）｜==> %s" % (best["S7"], best["desc"], verdict))

    # C2-色散因果检验
    cq = res["cells"]["p138_QC"]
    print("\n=== 附加因果检验 ===")
    print("  QC 的 C2 = %.1f（人类锚 %.1f，Cn %.1f）" % (cq["C2"], mu[3], res["cells"]["p138_Cn"]["C2"]))
    if cq["C2"] >= 150 and cq["d7"] > -0.3:
        print("  ⇒ C2 升到人类锚附近而色散未降 ⇒ **『水平-色散』因果假设被实验否证**（splice 预测确认）")
    elif cq["C2"] >= 150 and cq["d7"] <= -0.3:
        print("  ⇒ C2 升且色散降 ⇒ splice 的『水平与散布不可分离』需修正")
    else:
        print("  ⇒ C2 未达锚（%.1f），本批无法判该问题" % cq["C2"])
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
