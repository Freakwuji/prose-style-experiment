"""P120：约束上界（预注册 `plans/419`）——完美压住 k 个轴后色散最低能到多少。

零 LLM 调用：读既有特征缓存。
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

WIN = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_constraint_bound.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
BAND = 4.038
SRC = {
    "s1_lean6_200": ROOT / "results" / "qq_disp_screen_feats.json",
    "a_p23_s1_base": ROOT / "results" / "qq_pool_sweep_feats.json",
    "s1_zeroana_n120": ROOT / "results" / "qq_pool_sweep_feats.json",
    "s1_seam2_n140": ROOT / "results" / "qq_pool_sweep_feats.json",
}


def disp(Z):
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    return float(D[iu].mean())


def deff(Z):
    lam = np.clip(np.linalg.eigvalsh(np.cov(Z, rowvar=False))[::-1], 0, None)
    s = lam.sum()
    return float(s * s / float((lam ** 2).sum())) if s > 0 else float("nan")


def main() -> int:
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    out = {}
    print("人类带上界 %.3f；对每个池枚举全部 126 个轴子集\n" % BAND)
    for tag, src in SRC.items():
        cache = json.loads(src.read_text(encoding="utf-8"))
        keys = sorted([k for k in cache if k.startswith(tag + "|")],
                      key=lambda s: s.split("|", 1)[1])
        if len(keys) < 20:
            print("  %s 窗不足（%d）" % (tag, len(keys)))
            continue
        Z = (np.array([cache[k] for k in keys], float) - mu) / sd
        rec = {"windows": len(Z), "S_orig": round(disp(Z), 3), "deff_orig": round(deff(Z), 3),
               "best_by_k": {}}
        print("  %-18s 窗 %3d 原始 S %.3f D_eff %.3f" % (tag, len(Z), rec["S_orig"], rec["deff_orig"]))
        for k in range(1, 7):
            best = (9e9, None, None)
            for combo in itertools.combinations(range(7), k):
                W = Z.copy()
                W[:, list(combo)] = W[:, list(combo)].mean(0)
                s = disp(W)
                if s < best[0]:
                    best = (s, combo, deff(W))
            rec["best_by_k"][k] = {"S": round(best[0], 3), "deff": round(best[2], 3),
                                   "axes": [AX[i] for i in best[1]]}
            print("    压住 %d 轴 → S %.3f  D_eff %.3f  最佳子集 %s"
                  % (k, best[0], best[2], ",".join(AX[i] for i in best[1])))
        out[tag] = rec

    print("\n=== 判定 ===")
    verdicts = []
    for tag, rec in out.items():
        ok = [k for k in range(1, 5) if rec["best_by_k"][k]["S"] <= BAND]
        need = None
        for k in range(1, 7):
            if rec["best_by_k"][k]["S"] <= BAND:
                need = k; break
        rec["first_k_inband"] = need
        if ok:
            v = "%s：%s 即可进带（G1）" % (tag, ["k=%d" % k for k in ok])
        elif need is None:
            v = "%s：压到 6 轴也进不了带（比 G2 更强）" % tag
        else:
            v = "%s：需压住 %d 轴才进带（G2：≤4 轴不可能）" % (tag, need)
        print("  " + v)
        verdicts.append(v)
    out["_verdict"] = verdicts
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
