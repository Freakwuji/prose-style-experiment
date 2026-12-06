"""P118：76 个 s1 配置的 D_eff 普查（预注册 `plans/415`）——形状是不是不变量。

零 LLM 调用：读 `plans/407` 的特征缓存。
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
CACHE = ROOT / "results" / "qq_pool_sweep_feats.json"
SREF = ROOT / "results" / "qq_pool_sweep_fixedn.json"
OUT = ROOT / "results" / "qq_shape_sweep.json"
NFIX, DRAWS = 50, 5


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

    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    bytag: dict[str, list] = {}
    for k, v in cache.items():
        bytag.setdefault(k.split("|")[0], []).append(v)
    sref = {r["tag"]: r for r in json.loads(SREF.read_text(encoding="utf-8"))["rows"]}

    rng = np.random.default_rng(20261207)
    rows = []
    for tag, vals in sorted(bytag.items()):
        if len(vals) < NFIX:
            continue
        Z = (np.array(vals, float) - mu) / sd
        ds = [deff(Z[rng.choice(len(Z), NFIX, False)]) for _ in range(DRAWS)]
        rows.append({"tag": tag, "n": len(Z), "deff": round(float(np.mean(ds)), 3),
                     "deff_range": round(float(max(ds) - min(ds)), 3),
                     "S50": sref.get(tag, {}).get("S50_mean")})
    rows.sort(key=lambda r: r["deff"])
    print("配置数 %d（每池 n=50×%d）\n" % (len(rows), DRAWS))
    print("最接近人类（D_eff 最低）的 12 个：")
    for r in rows[:12]:
        print("  %-22s D_eff %.3f（极差 %.2f）S@50 %s 窗 %d"
              % (r["tag"], r["deff"], r["deff_range"], r["S50"], r["n"]))
    print("\n最各向同性（D_eff 最高）的 6 个：")
    for r in rows[-6:]:
        print("  %-22s D_eff %.3f（极差 %.2f）S@50 %s" % (r["tag"], r["deff"], r["deff_range"], r["S50"]))

    D = np.array([r["deff"] for r in rows])
    print("\nD_eff 分布：min %.3f / 中位 %.3f / max %.3f" % (D.min(), float(np.median(D)), D.max()))
    print("人类参照：韩松 1.215 / 刘慈欣 1.872 / 何夕 3.510 / 王晋康 4.205，均值 2.700")
    print("D_eff ≤3.0 的配置：%d / %d" % (int((D <= 3.0).sum()), len(D)))
    print("D_eff >4.0 的配置：%d / %d" % (int((D > 4.0).sum()), len(D)))
    both = [(r["tag"], r["deff"], r["S50"]) for r in rows if r["S50"] is not None]
    if len(both) > 3:
        a = np.array([x[1] for x in both]); b = np.array([x[2] for x in both])
        r = float(np.corrcoef(a, b)[0, 1])
        print("D_eff 与色散 S@50 的相关：%.3f（E3 判 |r|≥0.6）" % r)
        out_r = r
    else:
        out_r = None

    verdict = []
    if (D <= 3.0).any():
        verdict.append("E1 ✅ 存在 D_eff≤3.0 的配置 ⇒ 形状可被配置改变")
    else:
        verdict.append("E1 ❌ 无配置 ≤3.0")
    if (D > 4.0).all():
        verdict.append("E2 ❗ 全部 >4.0 ⇒ 形状是生成族不变量")
    else:
        verdict.append("E2 ❌ 有配置 ≤4.0：%s" % [r["tag"] for r in rows if r["deff"] <= 4.0][:6])
    if out_r is not None and abs(out_r) >= 0.6:
        verdict.append("E3 ✅ 形状与大小同向变动（|r|=%.2f）" % abs(out_r))
    elif out_r is not None:
        verdict.append("E3 ❌ 形状与大小相对独立（r=%.2f）" % out_r)
    print()
    for v in verdict:
        print("  " + v)
    OUT.write_text(json.dumps({"rows": rows, "human_mean": 2.700,
                               "min_deff": float(D.min()), "median_deff": float(np.median(D)),
                               "n_le3": int((D <= 3.0).sum()), "n_gt4": int((D > 4.0).sum()),
                               "corr_deff_S": out_r, "verdict": verdict},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
