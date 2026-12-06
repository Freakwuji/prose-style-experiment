"""P100 百分位仪器（去 den_all 依赖），预注册 `plans/379`。

p(x) = #{nn(y) < d(x)} / |D_h|，其中
  nn(y) = 人类点 y 到最近**异作者**点的距离（人类池内部）
  d(x)  = x 到最近人类点的距离
人类作者 p 应≈0.5；机器离群则 p 更高。**完全不出现 den_all。**

在两种池设计下各跑一遍以检验稳定性：
  A 等 120 × 4 人（480 点）
  B 全池 2032 + 刘慈欣 120（2152 点）
机器侧分场景（s1 / s3）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import windows  # noqa: E402

OUT = ROOT / "results" / "qq_pct_inst.json"
WIN = ROOT / "results" / "qq_human_win_feats.json"
MC = ROOT / "results" / "qq_M_win_feats2.json"
LIU = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
BOOT = 1000
EQ = 120


def dmat(X, Y):
    return np.sqrt(((X[:, None, :] - Y[None, :, :]) ** 2).sum(-1))


def read_smart(p: Path) -> str:
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def pct_stats(D_h: np.ndarray, dv: np.ndarray, rng) -> dict:
    p = np.searchsorted(np.sort(D_h), dv, side="right") / len(D_h)
    bs = [float(np.median(rng.choice(p, len(p), True))) for _ in range(BOOT)]
    return {"n": len(p), "p": float(np.median(p)),
            "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}


def run(tag: str, Hs: dict, Mz: dict, out: dict) -> None:
    names = list(Hs)
    H = np.vstack([Hs[a] for a in names])
    idx = np.concatenate([np.full(len(Hs[a]), i) for i, a in enumerate(names)])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    Z = (H - mu) / sd
    D = dmat(Z, Z)
    np.fill_diagonal(D, np.inf)
    same = idx[:, None] == idx[None, :]
    Dx = np.where(same, np.inf, D)
    nn = Dx.min(1)                       # 每个人类点到最近异作者的距离
    rng = np.random.default_rng(1000)

    print("\n=== %s（人类 %d 点）===" % (tag, len(Z)))
    res = {"authors": {}, "machine": {}}
    for i, a in enumerate(names):
        dv = nn[idx == i]                 # 该作者自己的 nn 值
        res["authors"][a] = pct_stats(nn, dv, rng)
    for a, v in sorted(res["authors"].items(), key=lambda kv: kv[1]["p"]):
        print("  %-4s p %.3f CI [%.3f, %.3f]（n=%d）" % (a, v["p"], v["ci"][0], v["ci"][1], v["n"]))
    hi = max(v["p"] for v in res["authors"].values())
    hi_ci = max(v["ci"][1] for v in res["authors"].values())
    lo = min(v["p"] for v in res["authors"].values())
    print("  人类带 p = [%.3f, %.3f]，上界 CI %.3f" % (lo, hi, hi_ci))

    for sc, X in Mz.items():
        st = pct_stats(nn, dmat(X, Z).min(1), rng)
        res["machine"][sc] = st
        if st["ci"][0] > hi:
            vd = "V1 ✅ 比最离群人类更离群（下界 %.3f > 带上界 %.3f）" % (st["ci"][0], hi)
        elif st["ci"][1] > lo and st["ci"][0] <= hi:
            vd = "V2 ❗ 与人类带重叠"
        else:
            vd = "V3 不确定"
        res["machine"][sc]["verdict"] = vd
        print("  机器 %s: p %.3f CI [%.3f, %.3f] ⇒ %s" % (sc, st["p"], st["ci"][0], st["ci"][1], vd))
    res.update({"lo": lo, "hi": hi, "hi_ci": hi_ci})
    out[tag] = res


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    base = {a: np.array(v, float) for a, v in d.items()}
    txt = read_smart(LIU)
    LF = np.array([[B.feat(s)[k] for k in AX] for s in windows(txt)], float)

    M = json.loads(MC.read_text(encoding="utf-8"))
    bysc = {}
    for r in M:
        bysc.setdefault(r["scene"], []).append(r["x"])
    mu0 = np.vstack(list(base.values())).mean(0)
    sd0 = np.vstack(list(base.values())).std(0, ddof=1)
    Mz = {s: (np.array(v, float) - mu0) / sd0 for s, v in bysc.items()}

    rng0 = np.random.default_rng(2024)
    eq = {}
    for a, v in base.items():
        sel = rng0.choice(len(v), min(EQ, len(v)), replace=False)
        eq[a] = v[np.sort(sel)]
    eq["刘慈欣"] = LF

    out = {}
    run("A_等120_4人", eq, Mz, out)
    full = dict(base)
    full["刘慈欣"] = LF
    run("B_全池_4人", full, Mz, out)

    print("\n=== 稳定性判定（本实验的主要目的）===")
    for sc in Mz:
        va = out["A_等120_4人"]["machine"][sc]["verdict"][:2]
        vb = out["B_全池_4人"]["machine"][sc]["verdict"][:2]
        print("  %s：等120 判 %s ｜ 全池 判 %s ⇒ %s"
              % (sc, va, vb, "稳定" if va == vb else "❗翻转（池构成敏感）"))

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
