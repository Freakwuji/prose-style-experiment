"""P133：C2 的族内配对检验（比 P132 的跨池相关更严）。

对每个族（池名前缀）内 ≥3 个池：算族内 Spearman(mean C2, S_{-C2})，
色散用**去掉 C2 的六轴**重算（同时避开构造性相关）。零 LLM。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
J = AX7.index("C2")
REST = [i for i in range(7) if i != J]
FEATS = [ROOT / "results" / "qq_pool_sweep_feats.json",
         ROOT / "results" / "qq_disp_screen_feats.json",
         ROOT / "results" / "qq_relax_feats.json",
         ROOT / "results" / "qq_axis_robustness_feats.json",
         ROOT / "results" / "qq_arrange_feats.json"]
TEN = ROOT / "results" / "qq_axis_tension.json"
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_c2_within.json"
MIN_POOLS = 3


def disp(Z):
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    return float(D[iu].mean())


def family(tag: str) -> str:
    for pre in ("seam2_1", "r64a", "r8k", "lean6", "a_", "p76", "qm_", "p8", "p9", "c_", "s1_"):
        if tag.startswith(pre):
            return pre
    return tag.split("_")[0]


def main() -> int:
    hum = json.loads(WINF.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    print("人类 C2 锚 = %.1f" % mu[J])

    cache: dict[str, list] = {}
    for p in FEATS:
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for k, v in d.items():
            if "|" in k and isinstance(v, list) and len(v) == 7:
                cache.setdefault(k, v)
    s7 = {r["tag"]: r["S7"] for r in json.loads(TEN.read_text(encoding="utf-8"))["rows"]}

    fams: dict[str, list] = {}
    for tag in sorted(s7):
        keys = [k for k in cache if k.startswith(tag + "|")]
        if len(keys) < 15:
            continue
        M = np.array([cache[k] for k in keys], float)
        c2 = float(M[:, J].mean())
        loo = disp((M[:, REST] - mu[REST]) / sd[REST])
        fams.setdefault(family(tag), []).append((tag, c2, loo, s7[tag]))

    print("\n族内检验（≥%d 池）" % MIN_POOLS)
    print("  族         池数  C2 范围            rho(族内)  结果")
    rows, out = [], {}
    for fam, items in sorted(fams.items(), key=lambda kv: -len(kv[1])):
        if len(items) < MIN_POOLS:
            continue
        c2 = np.array([x[1] for x in items])
        lo = np.array([x[2] for x in items])
        if c2.std() < 1e-6 or lo.std() < 1e-6:
            print("  %-10s %2d   C2 无变异（sd=%.2f），跳过" % (fam, len(items), c2.std()))
            continue
        ra = np.argsort(np.argsort(c2)); rb = np.argsort(np.argsort(lo))
        rho = float(np.corrcoef(ra, rb)[0, 1])
        rows.append((fam, len(items), rho))
        out[fam] = {"n": len(items), "rho": round(rho, 3),
                    "c2_range": [round(float(c2.min()), 1), round(float(c2.max()), 1)]}
        print("  %-10s %2d   %5.1f–%5.1f  %+8.3f  %s"
              % (fam, len(items), c2.min(), c2.max(), rho,
                 "✅同向（C2 越高越紧）" if rho <= -0.3 else
                 ("反向" if rho >= 0.3 else "无关")))
    if not rows:
        print("  无可用族")
        return 1
    rhos = np.array([r[2] for r in rows])
    w = np.array([r[1] for r in rows], float)
    print("\n加权平均 rho = %.3f（按池数加权，%d 族）｜负向族 %d/%d"
          % (float((rhos * w).sum() / w.sum()), len(rows), int((rhos < 0).sum()), len(rows)))
    neg = int((rhos <= -0.3).sum()); pos = int((rhos >= 0.3).sum())
    if neg >= 2 and neg > pos:
        v = "W1 ✅ 族内仍有同向证据（%d 族 rho≤−0.3，%d 族反向）⇒ C2 关系不只是族间混杂" % (neg, pos)
    elif pos >= neg:
        v = "W2 ❗ 族内检验不支持（%d 族反向 ≥ %d 族同向）⇒ C2 的跨池相关主要是族间混杂" % (pos, neg)
    else:
        v = "W3 证据不足（同向 %d / 反向 %d）" % (neg, pos)
    print("==> " + v)
    out["_verdict"] = v
    out["_weighted_rho"] = round(float((rhos * w).sum() / w.sum()), 3)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
