# -*- coding: utf-8 -*-
"""`plans/413`：把轴方差拆成题面 σ_q 与稿子 σ_doc，算"要几张题"。零额外调用。

用法：python -X utf8 code/qa_var_decomp.py
"""
from __future__ import annotations

import math
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402
import qa_p3_cvgate as G               # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = {
    1: ("a_p12_v2", "a_q2_s1_b"),
    2: ("a_p17_s2_base", "a_q2_s2_b"),
    3: ("a_p18_s3_base", "a_q2_s3_b"),
    4: ("a_p13_s4_base", "a_q2_s4_b"),
}
K1 = "，、；：,;:"
AXES = ["O3c", "S1", "ci", "edge_cv"]
SEED = 20261208
NBOOT = 1000


def cell(tag: str, scene: int):
    vals = {a: [] for a in AXES}
    for f in sorted((POOL / tag).glob("s%dc*.md" % scene)):
        t = f.read_text(encoding="utf-8-sig")
        ft = BS.feat(t)
        for a in ("O3c", "S1", "ci"):
            vals[a].append(ft[a])
        vals["edge_cv"].append(G.edge_cv(t, K1))
    return vals


CELLS = {(s, k): cell(tag, s) for s, (o, n) in PAIRS.items() for k, tag in (("old", o), ("new", n))}


def decompose(axis: str, data) -> dict:
    """data[(scene,kind)] = list of values. 返回 σ_q、σ_scene、σ_doc。"""
    within, q2, means = [], [], []
    for s in PAIRS:
        a = data[(s, "old")]
        b = data[(s, "new")]
        within += [st.variance(a), st.variance(b)]
        m1, m2 = st.mean(a), st.mean(b)
        corr = (st.variance(a) / len(a) + st.variance(b) / len(b)) / 4.0
        q2.append(max(0.0, ((m2 - m1) / 2.0) ** 2 - corr))
        means.append((m1 * len(a) + m2 * len(b)) / (len(a) + len(b)))
    sw2 = st.mean(within)
    nbar = st.mean([len(data[(s, k)]) for s in PAIRS for k in ("old", "new")])
    var_mean = st.variance(means)
    mean_samp = st.mean([st.variance(data[(s, k)]) / len(data[(s, k)]) for s in PAIRS for k in ("old", "new")])
    sq = math.sqrt(st.mean(q2))
    ssc = math.sqrt(max(0.0, var_mean - mean_samp))
    return dict(sq=sq, sscene=ssc, sdoc=math.sqrt(sw2), nbar=nbar)


def boot(axis: str):
    rnd = random.Random(SEED)
    out = []
    for _ in range(NBOOT):
        d = {}
        for key, vals in CELLS.items():
            v = vals[axis]
            d[key] = [v[rnd.randrange(len(v))] for _ in range(len(v))]
        r = decompose(axis, d)
        out.append((r["sq"], r["sscene"]))
    out.sort(key=lambda x: x[0])
    lo, hi = out[int(0.05 * NBOOT)], out[int(0.95 * NBOOT) - 1]
    return (lo[0], hi[0]), (lo[1], hi[1])


def k_needed(sq: float, target: float) -> float:
    return (sq / target) ** 2


def main() -> int:
    print("轴        σ_q(题面)  90%CI            σ_scene   σ_doc    k(T=1)  k(T=2)")
    res = {}
    for ax in AXES:
        r = decompose(ax, {k: v[ax] for k, v in CELLS.items()})
        ci_q, _ci_s = boot(ax)
        res[ax] = r
        print("%-9s %7.3f   [%5.3f,%5.3f]  %7.3f  %7.3f  %6.1f  %6.1f"
              % (ax, r["sq"], ci_q[0], ci_q[1], r["sscene"], r["sdoc"],
                 k_needed(r["sq"], 1.0), k_needed(r["sq"], 2.0)))

    # ---- 门线口径（0/1）：O3c 是否落在人类带内，这是"严格档"真正用的量 ----
    print("\n=== 门线口径：P(O3c ∈ [39.13, 78.26])（百分比点）===")
    ind = {}
    for key, vals in CELLS.items():
        v = vals["O3c"]
        ind[key] = [100.0 if 39.13 <= x <= 78.26 else 0.0 for x in v]
    rp = decompose("p", ind)
    print("每场景两题的比例：")
    for s in PAIRS:
        a, b = ind[(s, "old")], ind[(s, "new")]
        print("  s%d 旧 %.1f%% → 新 %.1f%%（差 %+.1fpp）"
              % (s, st.mean(a), st.mean(b), st.mean(b) - st.mean(a)))
    print("σ_q(门线) = %.2f pp ／ σ_scene = %.2f pp ／ k(T=2pp) = %.1f 张"
          % (rp["sq"], rp["sscene"], k_needed(rp["sq"], 2.0)))
    print("σ_q(均值口径, O3c) = %.2f 点 ／ σ_q(门线口径) = %.2f pp ⇒ 比值 %.1f×"
          % (res["O3c"]["sq"], rp["sq"], rp["sq"] / max(res["O3c"]["sq"], 1e-9)))

    o = res["O3c"]
    print("\n判据（O3c）：σ_q=%.2f vs 0.5·σ_doc=%.2f ⇒ J1 %s"
          % (o["sq"], 0.5 * o["sdoc"], "成立" if o["sq"] >= 0.5 * o["sdoc"] else "未成立"))
    k2 = k_needed(o["sq"], 2.0)
    print("k(T=2)=%.1f 张题 ⇒ J2 %s" % (k2, "可行（≤10）" if k2 <= 10 else "**不可行（>10）⇒ 只能报区间**"))
    print("J3：σ_q(edge_cv)=%.4f < 0.02 ⇒ %s"
          % (res["edge_cv"]["sq"], "成立" if res["edge_cv"]["sq"] < 0.02 else "未成立"))
    print("\n注：每场景仅 2 张题（df=1）⇒ σ_q 的区间很宽，只能当量级；交互未估。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
