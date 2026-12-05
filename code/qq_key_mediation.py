"""P29：配方效果能不能被句子属性中介（`plans/281`）。纯本地，0 次 API。

对每个 fill 键：实测 Δ|d| vs 由"属性Δ × 岭回归系数"预测的 Δ|d|，看跨键 Spearman。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

SENT = ROOT / "results" / "qq_sentence_d.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_key_mediation.json"


def spearman(a, b):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    ra = np.argsort(np.argsort(a))
    rb = np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def ridge(X, y, lam=1.0):
    n, p = X.shape
    A = X.T @ X + lam * np.eye(p)
    return np.linalg.solve(A, X.T @ y)


def fills(tag: str) -> tuple[list[str], dict]:
    d = POOL / tag
    if not d.is_dir():
        return [], {}
    sc = sorted(d.glob("s1c*.md.meta.json"))
    if not sc:
        return [], {}
    m = json.loads(sc[0].read_text(encoding="utf-8"))
    raw = m.get("fill") or ""
    keys = [x.strip() for x in str(raw).replace(",", " ").split() if x.strip()]
    return keys, m


def main() -> int:
    sent = json.loads(SENT.read_text(encoding="utf-8"))
    feats = sent["feats"]
    rows = sent["rows"]
    tags = [r["tag"] for r in rows]
    X = np.array([r["x"] for r in rows], float)
    y = np.array([r["l2"] for r in rows], float)

    # 标准化 + 岭回归
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1.0
    Z = (X - mu) / sd
    beta = ridge(Z, y - y.mean(), lam=1.0)

    keys_of = {}
    for t in tags:
        ks, _ = fills(t)
        keys_of[t] = set(ks)
    from collections import Counter
    allc = Counter(k for ks in keys_of.values() for k in ks)
    print("标签 %d 个，fill 键 %d 个：%s" % (len(tags), len(allc), ", ".join("%s(%d)" % (k, v) for k, v in allc.most_common(20))))

    res = []
    for k, cnt in allc.items():
        pres = np.array([k in keys_of[t] for t in tags])
        if pres.sum() < 6 or (~pres).sum() < 6:
            continue
        d_y = y[pres].mean() - y[~pres].mean()
        d_x = Z[pres].mean(0) - Z[~pres].mean(0)
        pred = float(beta @ d_x)
        res.append({"key": k, "n_present": int(pres.sum()), "obs": float(d_y), "pred": pred,
                    "resid": float(d_y - pred)})

    print("\n%-14s %4s %9s %9s %9s" % ("键", "含批", "实测Δ|d|", "预测Δ|d|", "残差"))
    for r in sorted(res, key=lambda r: -abs(r["obs"]))[:15]:
        print("%-14s %4d %9.3f %9.3f %9.3f" % (r["key"], r["n_present"], r["obs"], r["pred"], r["resid"]))

    obs = [r["obs"] for r in res]
    pred = [r["pred"] for r in res]
    rho = spearman(pred, obs)
    print("\n键数 %d，Spearman(预测, 实测) = %+.3f" % (len(res), rho))
    m1 = rho >= 0.50
    m2 = rho <= 0.20
    print("判据：M1 被中介=%s | M2 未被中介=%s | M3 部分=%s" % (m1, m2, not m1 and not m2))
    worst = sorted(res, key=lambda r: -abs(r["resid"]))[:3]
    print("预测最失败的键：", [(r["key"], round(r["obs"], 2), round(r["pred"], 2)) for r in worst])
    print("\n岭回归系数（标准化，供参考）：")
    for f, b in sorted(zip(feats, beta), key=lambda t: -abs(t[1])):
        print("   %-10s %+.3f" % (f, b))

    # ---- 共线性诊断（关键：判断 rho 是不是退化结果）----
    from itertools import combinations
    sig = {}
    for k, _ in allc.items():
        sig[k] = tuple(sorted(t for t in tags if k in keys_of[t]))
    groups = {}
    for k, s in sig.items():
        groups.setdefault(s, []).append(k)
    print("\n== 共线性诊断 ==")
    print("不同的键-批次签名组数：%d" % len(groups))
    for s, ks in sorted(groups.items(), key=lambda kv: -len(kv[0]))[:8]:
        if len(s) >= 6:
            print("   %d 批：%s" % (len(s), "+".join(ks)))
    fillsets = {}
    for t in tags:
        fillsets.setdefault(tuple(sorted(keys_of[t])), []).append(t)
    print("不同的 fill 组合数：%d" % len(fillsets))
    for fs, ts in sorted(fillsets.items(), key=lambda kv: -len(kv[1]))[:8]:
        print("   %2d 批 | %s" % (len(ts), ",".join(fs)))
    # 有效独立组数（按签名组算，只用 >=6 批的组）
    indep = [ks for s, ks in groups.items() if len(s) >= 6]
    print("有效独立组数（>=6 批）：%d ⇒ Spearman 的有效 n = %d" % (len(indep), len(indep)))
    # 组级 ρ（每组取均值一次，不用克隆键重复计权）
    gres = []
    for ks in indep:
        k0 = ks[0]
        gres.append([r for r in res if r["key"] == k0][0])
    if len(gres) >= 3:
        grho = spearman([r["pred"] for r in gres], [r["obs"] for r in gres])
        print("组级 Spearman（每组 1 票，n=%d）= %+.3f" % (len(gres), grho))
    else:
        grho = float("nan")
        print("组级样本不足（<3），无法做秩相关")

    OUT.write_text(json.dumps({"n_tags": len(tags), "n_keys": len(res), "spearman": rho,
                               "n_groups": len(indep), "group_spearman": grho,
                               "M1": bool(m1), "M2": bool(m2), "keys": res,
                               "beta": dict(zip(feats, beta.tolist())),
                               "note": "plans/281 P29 中介矩阵；描述性非因果"},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
