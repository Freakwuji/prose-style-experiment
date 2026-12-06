# -*- coding: utf-8 -*-
"""`plans/423`：σ 组件的**唯一出口**（doc-weighted 口径）。零额外调用。

其它脚本要算 σ_场景/σ_题面/σ_稿，**必须**从这里取，不要再自己写一遍（第 13/14 条自查的教训）。
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

POOL = ROOT / "results" / "pool_n19"
PAIRS = {
    1: ("a_p12_v2", "a_q2_s1_b"),
    2: ("a_p17_s2_base", "a_q2_s2_b"),
    3: ("a_p18_s3_base", "a_q2_s3_b"),
    4: ("a_p13_s4_base", "a_q2_s4_b"),
}


def cell_values(tag, scene, key):
    import band_twoside as BS
    import qa_p3_cvgate as G
    out = []
    for f in sorted((POOL / tag).glob("s%dc*.md" % scene)):
        t = f.read_text(encoding="utf-8-sig")
        ft = BS.feat(t)
        if key == "strict":
            out.append(1.0 if (600 <= ft["len"] <= 900 and ft["C3"] == 0
                               and 39.13 <= ft["O3c"] <= 78.26) else 0.0)
        elif key == "len":
            out.append(1.0 if 600 <= ft["len"] <= 900 else 0.0)
        elif key == "clean":
            out.append(1.0 if (600 <= ft["len"] <= 900 and ft["C3"] == 0) else 0.0)
        elif key == "edge_cv":
            out.append(G.edge_cv(t, "，、；：,;:"))
        else:
            out.append(float(ft[key]))
    return out


def components(key, pairs=None):
    """doc-weighted：返回 dict(sa=σ_场景, sb=σ_题面, se=σ_稿, scene_vals)。"""
    pairs = pairs or PAIRS
    data = {(s, q): cell_values(tag, s, key) for s, (a, b) in pairs.items()
            for q, tag in (("old", a), ("new", b))}
    p_s, n_s, v_s, q2, within = [], [], [], [], []
    med = {"old": [], "new": []}
    for s in pairs:
        vals = data[(s, "old")] + data[(s, "new")]
        n = len(vals)
        p = st.mean(vals)
        p_s.append(p)
        n_s.append(n)
        v_s.append(p * (1 - p) / n if key in ("strict", "len", "clean") else st.variance(vals) / n)
        a = data[(s, "old")]
        b = data[(s, "new")]
        va = (st.mean(a) * (1 - st.mean(a)) / len(a)) if key in ("strict", "len", "clean") else st.variance(a) / len(a)
        vb = (st.mean(b) * (1 - st.mean(b)) / len(b)) if key in ("strict", "len", "clean") else st.variance(b) / len(b)
        q2.append(max(0.0, ((st.mean(b) - st.mean(a)) / 2.0) ** 2 - (va + vb) / 4.0))
        med["old"].append(st.median(a))
        med["new"].append(st.median(b))
        for q in ("old", "new"):
            v = data[(s, q)]
            if key in ("strict", "len", "clean"):
                within.append(st.mean(v) * (1 - st.mean(v)))
            else:
                within.append(st.variance(v))
    sa2 = st.variance(p_s) - st.mean(v_s)
    return dict(sa=math.sqrt(max(0.0, sa2)), sb=math.sqrt(st.mean(q2)),
                se=math.sqrt(st.mean(within)), scene_vals=p_s, n_s=n_s,
                raw_sd=math.sqrt(st.variance(p_s)),
                samp_sd=math.sqrt(st.mean(v_s)))


def sigma_scene(key, pairs=None):
    return components(key, pairs)["sa"]


def best_design(sa, sb, se, budget, smax=60):
    best = None
    for S in range(2, smax + 1):
        for Q in range(1, 9):
            n = int(budget // (S * Q))
            if n < 30:
                continue
            var = sa ** 2 / S + sb ** 2 / (S * Q) + se ** 2 / (S * Q * n)
            cand = (var, S, Q, n)
            if best is None or cand[0] < best[0]:
                best = cand
    return best
