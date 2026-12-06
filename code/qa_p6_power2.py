# -*- coding: utf-8 -*-
"""`plans/419`：P6 骨架×配方 2×2 交互，在七种指标上重算功效。零额外调用。

用法：python -X utf8 code/qa_p6_power2.py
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
CELLS = {
    ("state", "dense"): "a_p20_s1_base",
    ("state", "nodense"): "a_p15_s1_nodense",
    ("chain", "dense"): "a_p19_c1_base",
    ("chain", "nodense"): "a_p19_c1_nodense",
}
K1 = "，、；：,;:"
LO, HI = 39.13, 78.26
SEED = 20261208
NBOOT = 1000
TARGET = {"长度门": 5.0, "干净稿": 5.0, "严格": 5.0, "edge_cv": 0.02, "O3c": 5.0, "S1": 5.0, "ci": 5.0}


def load(tag):
    rows = []
    for f in sorted((POOL / tag).glob("s1c*.md")):
        t = f.read_text(encoding="utf-8-sig")
        ft = BS.feat(t)
        rows.append({
            "长度门": 100.0 if 600 <= ft["len"] <= 900 else 0.0,
            "干净稿": 100.0 if (600 <= ft["len"] <= 900 and ft["C3"] == 0) else 0.0,
            "严格": 100.0 if (600 <= ft["len"] <= 900 and ft["C3"] == 0 and LO <= ft["O3c"] <= HI) else 0.0,
            "edge_cv": G.edge_cv(t, K1),
            "O3c": ft["O3c"], "S1": ft["S1"], "ci": ft["ci"],
        })
    return rows


DATA = {k: load(tag) for k, tag in CELLS.items()}
METRICS = list(TARGET)


def dd(axis, d=None):
    d = d or DATA
    m = {}
    for k in CELLS:
        v = [r[axis] for r in d[k]]
        m[k] = st.mean(v)
    return (m[("chain", "nodense")] - m[("chain", "dense")]) - \
           (m[("state", "nodense")] - m[("state", "dense")]), m


def boot_se(axis):
    rnd = random.Random(SEED)
    out = []
    for _ in range(NBOOT):
        d = {}
        for k, rows in DATA.items():
            d[k] = [rows[rnd.randrange(len(rows))] for _ in range(len(rows))]
        out.append(dd(axis, d)[0])
    return st.stdev(out)


def main() -> int:
    print("指标        n/格   state_dense state_nd chain_dense chain_nd   ΔΔ       SE     MDE    z    n*(目标)")
    verdict = {}
    for ax in METRICS:
        d, m = dd(ax)
        se = boot_se(ax)
        mde = 2.8 * se
        z = abs(d) / mde if mde > 0 else float("inf")
        n_now = st.mean([len(v) for v in DATA.values()])
        nstar = n_now * (se / (TARGET[ax] / 2.8)) ** 2
        verdict[ax] = dict(d=d, se=se, mde=mde, z=z, nstar=nstar,
                           cells=(m[("state", "dense")], m[("state", "nodense")],
                                  m[("chain", "dense")], m[("chain", "nodense")]))
        print("%-10s %4d  %11.2f %8.2f %11.2f %8.2f %+7.2f %6.2f %6.2f %5.2f  %7.0f"
              % (ax, n_now, *verdict[ax]["cells"], d, se, mde, z, nstar))

    cl, ec = verdict["干净稿"], verdict["edge_cv"]
    print("\nJ1：干净稿 ΔΔ %+.2f、MDE %.2f、z %.2f ⇒ %s"
          % (cl["d"], cl["mde"], cl["z"], "成立（旧结论复现：未能证明）" if cl["z"] < 1 else "未成立"))
    print("J2：edge_cv ΔΔ %+.4f、MDE %.4f、z %.2f ⇒ %s"
          % (ec["d"], ec["mde"], ec["z"], "成立（换指标救得了）" if ec["z"] >= 1 else "未成立（换指标也救不了）"))
    print("J3：edge_cv n*(目标0.02) = %.0f %s ／ 干净稿 n*(目标5pp) = %.0f %s"
          % (ec["nstar"], "≤120 ⇒ 已够" if ec["nstar"] <= 120 else ">120",
             cl["nstar"], ">1000 ⇒ 预算不可行" if cl["nstar"] > 1000 else "≤1000"))

    # 交互方向在多指标间是否一致
    pos = [ax for ax in METRICS if verdict[ax]["d"] > 0]
    print("\nΔΔ 为正的指标：%s（%d/%d）⇒ 交互方向%s"
          % ("、".join(pos) if pos else "无", len(pos), len(METRICS),
             "一致为正" if len(pos) == len(METRICS) else ("一致为负" if not pos else "**不一致**")))
    print("\n注：只有 s1 一个场景；四格不同批次 ⇒ 交互含批次效应；7 个指标未做多重校正。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
