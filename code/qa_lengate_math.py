# -*- coding: utf-8 -*-
"""`plans/764`：**长度门的数学上界**（0 calls）。

给定稿长的均值 μ 与标准差 σ，「落在 [600, 900]」的概率有上界：
    P = Φ((900−μ)/σ) − Φ((600−μ)/σ)，对 μ 最大化 ⇒ μ=750 时 P = 2Φ(150/σ) − 1。
所以**长度门的上界只由 σ 决定**：
    σ=150 ⇒ 68.3% ｜σ=120 ⇒ 78.9% ｜σ=100 ⇒ 86.6% ｜σ=80 ⇒ 93.9% ｜σ=60 ⇒ 98.8%
本工具对每一臂实测 μ/σ/长度门，并给出「该 σ 下的理论上界」与「达到上界所需的均值」，
从而判断一臂的长度门是**分布限制**还是**均值偏移**。

用法：python -X utf8 code/qa_lengate_math.py [--scene 4] [--limit 40]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")


def phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def gate_mu_sigma(mu: float, sd: float, lo: int = 600, hi: int = 900) -> float:
    if sd <= 0:
        return 1.0 if lo <= mu <= hi else 0.0
    return phi((hi - mu) / sd) - phi((lo - mu) / sd)


def ceiling(sd: float, lo: int = 600, hi: int = 900) -> float:
    """任意均值下可达的最大比例（μ = 窗口中心）。"""
    c = (lo + hi) / 2.0
    return gate_mu_sigma(c, sd, lo, hi)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=0, help="0=全部")
    ap.add_argument("--limit", type=int, default=40)
    a = ap.parse_args()
    scenes = [a.scene] if a.scene else [1, 2, 3, 4]
    rows = []
    for tag in sorted(os.listdir(POOL)):
        if not tag.startswith("a_"):
            continue
        d = os.path.join(POOL, tag)
        for sc in scenes:
            pat = re.compile(r"s%dc.*\.md$" % sc)
            fs = sorted(f for f in os.listdir(d) if pat.match(f))
            if len(fs) < 8:
                continue
            L = []
            for f in fs:
                t = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
                L.append(G.CJK(t))
            mu = st.mean(L)
            sd = st.pstdev(L)
            obs = sum(1 for x in L if 600 <= x <= 900) / len(L)
            rows.append({"tag": tag, "scene": sc, "n": len(L), "mu": round(mu, 1),
                         "sd": round(sd, 1), "median": round(st.median(L)),
                         "obs_gate": round(obs, 3),
                         "pred_gate": round(gate_mu_sigma(mu, sd), 3),
                         "ceil_gate": round(ceiling(sd), 3)})

    rows.sort(key=lambda r: (r["scene"], -r["obs_gate"]))
    print("== 长度门：观测 vs 正态预测 vs 该 σ 下的上界 ==")
    shown = 0
    for r in rows:
        if shown >= a.limit:
            break
        shown += 1
        print("%-30s s%d n%3d ｜μ %6.1f ｜σ %5.1f ｜观测 %5.1f%% ｜预测 %5.1f%% ｜上界 %5.1f%% ｜差 %+5.1fpp"
              % (r["tag"][:30], r["scene"], r["n"], r["mu"], r["sd"],
                 100 * r["obs_gate"], 100 * r["pred_gate"], 100 * r["ceil_gate"],
                 100 * (r["obs_gate"] - r["pred_gate"])))

    print("\n== 按场景汇总（medians）==")
    for sc in scenes:
        sub = [r for r in rows if r["scene"] == sc]
        if not sub:
            continue
        print(" 场景 %d：%d 臂 ｜σ 中位 %.1f ｜观测门中位 %.1f%% ｜上界中位 %.1f%% ｜μ 偏离窗口中心的臂 %d/%d"
              % (sc, len(sub), st.median([r["sd"] for r in sub]),
                 100 * st.median([r["obs_gate"] for r in sub]),
                 100 * st.median([r["ceil_gate"] for r in sub]),
                 sum(1 for r in sub if not (600 <= r["mu"] <= 900)), len(sub)))

    p = os.path.join(ROOT, "results", "qa_lengate_math.json")
    json.dump(rows, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n→ " + p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
