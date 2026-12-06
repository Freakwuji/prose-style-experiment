"""P87b 判定（`plans/342 §五`）：only3 三批 vs lean6 四批，Welch t（单侧）。

两套口径：
· 全文（预注册主口径）
· 统一截到 750 字（长度匹配敏感性分析，见 `plans/343`）
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_p87b.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CJK = re.compile(r"[\u4e00-\u9fff]")
LEAN6 = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
ONLY3 = ["p84b_only3_200", "p84b_only3_s9930", "p84b_only3_s9940"]
T = 750


def cap(text: str, n: int) -> str:
    idx = [m.start() for m in CJK.finditer(text)]
    if len(idx) <= n:
        return text
    cut = idx[n - 1] + 1
    head = text[:cut]
    k = head.rfind("。")
    return head[: k + 1] if k >= int(cut * 0.8) else head


def feats(tag: str, n: int | None) -> np.ndarray:
    rows = []
    for f in sorted((POOL / tag).glob("*.md")):
        t = f.read_text(encoding="utf-8-sig")
        if n:
            t = cap(t, n)
        ft = B.feat(t)
        rows.append([ft[a] for a in AX])
    return np.array(rows, float)


def welch(a: list[float], b: list[float]) -> tuple[float, float]:
    a, b = np.array(a), np.array(b)
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    t = (a.mean() - b.mean()) / math.sqrt(va + vb)
    df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    # 单侧 p：用正态近似 + df 修正的 t 分布近似（Abramowitz-Stegun 不便，用 math.erfc 近似 df 大时）
    p_one = 0.5 * math.erfc(t / math.sqrt(2)) if df > 30 else _t_sf(t, df)
    return t, p_one


def _t_sf(t: float, df: float) -> float:
    """单侧 t 尾概率（数值积分）。"""
    x = df / (df + t * t)
    # 用不完全 beta 的连分式太麻烦，改用 Simpson 积分
    from math import lgamma, exp, log, pi, sqrt

    def pdf(u: float) -> float:
        return exp(lgamma((df + 1) / 2) - lgamma(df / 2) - 0.5 * log(df * pi)
                   - (df + 1) / 2 * log(1 + u * u / df))

    lo, hi = t, t + 60.0
    if t < 0:
        return 1.0 - _t_sf(-t, df)
    n = 4000
    h = (hi - lo) / n
    s = pdf(lo) + pdf(hi)
    for i in range(1, n):
        s += pdf(lo + i * h) * (4 if i % 2 else 2)
    return s * h / 3


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    iC = AX.index("C")
    res = {}
    for label, n in (("全文", None), ("等长750", T)):
        print("=== %s ===" % label)
        store = {}
        for grp, tags in (("lean6", LEAN6), ("only3", ONLY3)):
            aucs, l2s, czs = [], [], []
            for tag in tags:
                M = feats(tag, n)
                z = (M.mean(0) - mu) / sd
                a = half_auc(H, M, 30, seed=47)
                aucs.append(a)
                l2s.append(float(np.linalg.norm(z)))
                czs.append(float(z[iC]))
                print("  %-7s %-20s AUC=%.4f |d|=%.3f C_z=%+.2f"
                      % (grp, tag, a, np.linalg.norm(z), z[iC]))
            store[grp] = dict(aucs=aucs, l2=l2s, cz=czs)
            print("  %-7s 均值 AUC=%.4f  SD=%.4f  |d|=%.3f  |C_z|均值=%.2f"
                  % (grp, np.mean(aucs), np.std(aucs, ddof=1),
                     np.mean(l2s), np.mean(np.abs(czs))))
        t, p = welch(store["only3"]["aucs"], store["lean6"]["aucs"])
        delta = float(np.mean(store["only3"]["aucs"]) - np.mean(store["lean6"]["aucs"]))
        print("  ⇒ ΔAUC = %+.4f ／ Welch t = %.2f ／ 单侧 p = %.3f" % (delta, t, p))
        res[label] = dict(lean6=store["lean6"], only3=store["only3"],
                          delta=delta, t=float(t), p=float(p))
        print()

    full = res["全文"]
    print("=== 判据（`plans/342 §五`，主口径=全文）===")
    base = "3 批均值 %.4f（门槛 0.790）／ 单侧 p=%.3f" % (
        np.mean(full["only3"]["aucs"]), full["p"])
    if full["p"] < 0.05 and np.mean(full["only3"]["aucs"]) <= 0.790:
        v = "R1 ✅ 确立：only3 优于 lean6"
    elif np.mean(full["only3"]["aucs"]) <= 0.790:
        v = "R2 ⚠️ 方向一致但不显著"
    else:
        v = "R3 ❌ 无差别：only3 的 0.784 是批噪"
    print("  " + base)
    print("  ⇒ %s" % v)
    print("  敏感性（等长 750）：ΔAUC=%+.4f  p=%.3f"
          % (res["等长750"]["delta"], res["等长750"]["p"]))
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
