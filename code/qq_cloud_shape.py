"""P117：云的形状（预注册 `plans/413`）——有效维度与 PC1 占比，零 LLM 调用。

统一 n=50、5 次抽样；人类侧四作者，机器侧四批。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

WIN = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
M2 = ROOT / "results" / "qq_M_win_feats2.json"
OUT = ROOT / "results" / "qq_cloud_shape.json"
NFIX, DRAWS = 50, 5


def shape(Z):
    """返回 (PC1 占比, 有效维度 D_eff)。"""
    C = np.cov(Z, rowvar=False)
    lam = np.linalg.eigvalsh(C)[::-1]
    lam = np.clip(lam, 0, None)
    s = lam.sum()
    if s <= 0:
        return float("nan"), float("nan")
    return float(lam[0] / s), float(s * s / float((lam ** 2).sum()))


def main() -> int:
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    M = {}
    rows = json.loads(M2.read_text(encoding="utf-8"))
    for r in rows:
        if r.get("scene") != "s1":
            continue
        M.setdefault(r["tag"], []).append(r["x"])

    rng = np.random.default_rng(20261207)
    res = {"human": {}, "machine": {}}
    print("=== 人类作者（n=50×5）===")
    for a in sorted(H):
        Z = (H[a] - mu) / sd
        P, D = [], []
        for _ in range(DRAWS):
            idx = rng.choice(len(Z), min(NFIX, len(Z)), False)
            p, d = shape(Z[idx])
            P.append(p); D.append(d)
        res["human"][a] = {"n": len(Z), "pc1": round(float(np.mean(P)), 3),
                           "deff": round(float(np.mean(D)), 3),
                           "deff_range": round(float(max(D) - min(D)), 3)}
        print("  %-6s PC1 %.3f  D_eff %.3f（极差 %.2f）" % (a, res["human"][a]["pc1"],
                                                        res["human"][a]["deff"],
                                                        res["human"][a]["deff_range"]))
    print("\n=== 机器批次（n=50×5）===")
    for tag in sorted(M):
        Z = (np.array(M[tag], float) - mu) / sd
        if len(Z) < NFIX:
            print("  %-16s 窗 %d 不足" % (tag, len(Z)))
            continue
        P, D = [], []
        for _ in range(DRAWS):
            idx = rng.choice(len(Z), NFIX, False)
            p, d = shape(Z[idx])
            P.append(p); D.append(d)
        res["machine"][tag] = {"n": len(Z), "pc1": round(float(np.mean(P)), 3),
                               "deff": round(float(np.mean(D)), 3),
                               "deff_range": round(float(max(D) - min(D)), 3)}
        print("  %-16s 窗 %3d PC1 %.3f  D_eff %.3f（极差 %.2f）"
              % (tag, len(Z), res["machine"][tag]["pc1"], res["machine"][tag]["deff"],
                 res["machine"][tag]["deff_range"]))

    hd = [v["deff"] for v in res["human"].values()]
    md = [v["deff"] for v in res["machine"].values()]
    if hd and md:
        diff = float(np.mean(md) - np.mean(hd))
        print("\n人类 D_eff 均值 %.3f（%s）" % (np.mean(hd), [round(x, 2) for x in hd]))
        print("机器 D_eff 均值 %.3f（%s）" % (np.mean(md), [round(x, 2) for x in md]))
        print("差值（机器−人类）= %+.3f" % diff)
        if diff >= 1.0:
            vd = "D1 ❗ 形状不同：机器更各向同性"
        elif diff <= -1.0:
            vd = "D3 ❗ 反向：机器更低维"
        elif abs(diff) < 0.5:
            vd = "D2 形状无差别"
        else:
            vd = "D4 在 0.5～1.0 之间，按预注册不作结论"
        print("==> " + vd)
        res["_diff"] = diff
        res["_verdict"] = vd
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
