# -*- coding: utf-8 -*-
"""`plans/418`：轴的信噪比 SNR = |人机差| / 题面噪声 σ_q（**中位口径**）。零额外调用。

用法：python -X utf8 code/qa_axis_snr.py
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
H = dict(BS.H)
H["edge_cv"] = 0.561          # 三位科幻作者、分句口径的人类锚（见 plans/408）


def cell(tag, scene):
    v = {a: [] for a in AXES}
    for f in sorted((POOL / tag).glob("s%dc*.md" % scene)):
        t = f.read_text(encoding="utf-8-sig")
        ft = BS.feat(t)
        for a in ("O3c", "S1", "ci"):
            v[a].append(ft[a])
        v["edge_cv"].append(G.edge_cv(t, K1))
    return v


CELLS = {(s, k): cell(tag, s) for s, (o, n) in PAIRS.items() for k, tag in (("old", o), ("new", n))}


def se_med(v):
    return 1.253 * (st.stdev(v) if len(v) > 1 else 0.0) / math.sqrt(len(v))


def sigma_q(axis, data, kind="median"):
    q2 = []
    for s in PAIRS:
        a, b = data[(s, "old")], data[(s, "new")]
        A = st.median(a) if kind == "median" else st.mean(a)
        B = st.median(b) if kind == "median" else st.mean(b)
        corr = (se_med(a) ** 2 + se_med(b) ** 2) / 4.0
        q2.append(max(0.0, ((B - A) / 2.0) ** 2 - corr))
    return math.sqrt(st.mean(q2))


def boot_sq(axis):
    rnd = random.Random(SEED)
    out = []
    for _ in range(NBOOT):
        d = {}
        for key, vals in CELLS.items():
            v = vals[axis]
            d[key] = [v[rnd.randrange(len(v))] for _ in range(len(v))]
        out.append(sigma_q(axis, d))
    out.sort()
    return out[int(0.05 * NBOOT)], out[int(0.95 * NBOOT) - 1]


def main() -> int:
    print("轴        机器中位    H(人类)    Δ        σ_q(中位)  90%CI          SNR    k(噪声≤Δ/3)")
    rows = {}
    for ax in AXES:
        allv = [x for k, v in CELLS.items() for x in v[ax]]
        med = st.median(allv)
        delta = med - H[ax]
        sq = sigma_q(ax, {k: v[ax] for k, v in CELLS.items()})
        lo, hi = boot_sq(ax)
        snr = abs(delta) / sq if sq > 0 else float("inf")
        k = (3 * sq / abs(delta)) ** 2 if delta else float("inf")
        rows[ax] = dict(med=med, delta=delta, sq=sq, ci=(lo, hi), snr=snr, k=k, n=len(allv))
        print("%-9s %9.2f %9.2f %+9.2f  %9.3f  [%7.3f,%6.3f]  %6.1f  %6.1f"
              % (ax, med, H[ax], delta, sq, lo, hi, snr, k))

    e, c, o = rows["edge_cv"], rows["ci"], rows["O3c"]
    others = max(rows[a]["snr"] for a in AXES if a != "edge_cv")
    print("\nJ1：edge_cv SNR %.1f ≥3 %s ／ ≥2×其余最大(%.1f) %s ⇒ %s"
          % (e["snr"], e["snr"] >= 3, others, e["snr"] >= 2 * others,
             "成立" if (e["snr"] >= 3 and e["snr"] >= 2 * others) else "未成立"))
    print("J2：ci SNR %.2f <1 ⇒ %s" % (c["snr"], "成立（不可作门）" if c["snr"] < 1 else "未成立"))
    print("J3：O3c SNR %.1f <3 ⇒ %s" % (o["snr"], "成立（需多题分辨）" if o["snr"] < 3 else "未成立"))
    print("\n注：Δ 用人类中位锚 H（40 篇样本）⇒ 人类侧采样误差未并入分母；σ_q 的 df=1，区间宽。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
