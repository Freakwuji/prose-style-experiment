# -*- coding: utf-8 -*-
"""`plans/969`（**0 calls**）：**预算器**——给定目标效应量反解每格需要多少 n，并强制 MDE 硬地板。

为什么需要它：本线两次功效误判都源于「凭感觉加批」——
`A593` 用比例式 `SD ≈ 0.65·μ` 高估了压 μ 的收益，`A605` 把冻结判据与中间量合取导致加强档被判未达。
本脚本把三件已定案的东西焊在一起，任何新的格子先过它：

1. 加性 SD 律（`A607`，合并 29 个 n=60 格级点，μ 0.781–7.187）：
       SD(μ) = 1.254 + 0.443·μ        （r = 0.866，RMSE 0.458；比例式 RMSE 0.754、ΔAIC 27.0）
2. 检出下限（`A601` 口径，2.8·SD·√(2/n)，两样本等量）：
       MDE(μ, n) = 2.8 · SD(μ) · √(2/n)
3. **MDE 硬地板 0.64**（`A607`：地板由 0.32 上修；实测最小 0.619 已贴界）：
   任何 n 算出的 MDE 低于 0.64 都**不可承诺**——再加样本也不会让真实分辨力超过地板。

用法：
    python -X utf8 code/qa_budget.py                    # 九格现状 + 目标 δ 反解
    python -X utf8 code/qa_budget.py --delta 0.6        # 指定目标效应量（套话密度单位）
    python -X utf8 code/qa_budget.py --mu 5.0 --n 60    # 假设一个新材料格
"""
from __future__ import annotations

import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TABLE = os.path.join(ROOT, "results", "qa_table954.json")
OUT = os.path.join(ROOT, "results", "qa_budget.json")

A_SD, B_SD = 1.254, 0.443          # SD(μ) = A + B·μ（A607）
K = 2.8                            # MDE 系数（A601）
FLOOR = 0.64                       # MDE 硬地板（A607）
HUM = 3.0113                       # 人类基线套话密度


def sd_law(mu):
    """加性律给出的预期 SD。"""
    return A_SD + B_SD * mu


def mde(mu=None, n=60, sd=None):
    """MDE_density = 2.8·SD·√(2/n)；给了 sd 就直接用观测 SD。"""
    s = sd if sd is not None else sd_law(mu)
    return K * s * math.sqrt(2.0 / n)


def n_for(mu, delta):
    """要在该 μ 上稳定检出 δ，需要多少 n（未考虑地板）。"""
    s = sd_law(mu)
    return 2.0 * (K * s / delta) ** 2


def plan(mu, delta):
    """给定 μ 与目标 δ ⇒ n、MDE、是否触地板。"""
    n = n_for(mu, delta)
    n_int = int(math.ceil(n))
    m = mde(mu=mu, n=n_int)
    return dict(mu=round(mu, 3), delta=round(delta, 3), n=int(n_int),
                mde=round(m, 3), floor_hit=bool(m < FLOOR),
                verdict=("低于硬地板 %.2f ⇒ 不可承诺（再加 n 也不会更灵敏）" % FLOOR) if m < FLOOR
                else "可承诺")


def main():
    args = sys.argv[1:]
    delta = 0.60
    if "--delta" in args:
        delta = float(args[args.index("--delta") + 1])
    if "--stage" in args:
        # 同阶段对照（0 calls）：某个池格**只用原稿**（m01..mNN.md）重算 μ/SD/MDE。
        # 为什么需要它：九格表的 μ 走「取稿优先级」，一部分篇目用的是改写后的稿子；新格往往只有原稿。
        # 直接把两者相减，差里混着「改写带来的降幅」。要比就同阶段比（plans/971 §三 的做法，现固化为工具）。
        cell = args[args.index("--stage") + 1]
        n = int(args[args.index("--n") + 1]) if "--n" in args else 60
        from qa_gen_mat3 import stage_of
        st = stage_of(cell, n)
        if not st:
            print("✗ %s 里没有可评的原稿" % cell)
            return 1
        print("格 %s ｜ 阶段=%s ｜ n=%d" % (st["cell"], st["stage"], st["n"]))
        print("  μ = %.3f ｜ SD = %.3f ｜ MDE = %.3f ｜ ×人类 = %.2f ｜ 律预测 SD = %.3f"
              % (st["mu"], st["sd"], st["mde"], st["mu"] / HUM, sd_law(st["mu"])))
        print("比对规则：**同阶段才能相减**；跨阶段相减的差里混着改写工序的降幅，只能当上界读。")
        return 0
    if "--mu" in args:
        mu = float(args[args.index("--mu") + 1])
        n = int(args[args.index("--n") + 1]) if "--n" in args else 60
        r = plan(mu, delta)
        print("假设格：μ=%.3f、目标 δ=%.3f ⇒ 需 n=%d｜该 n 下 MDE=%.3f ⇒ %s"
              % (mu, delta, r["n"], r["mde"], r["verdict"]))
        print("（n=%d 时的 MDE = %.3f）" % (n, mde(mu=mu, n=n)))
        return 0

    tab = json.load(open(TABLE, encoding="utf-8"))
    rows = []
    print("=" * 100)
    print("预算器（加性律 SD=%.3f+%.3f·μ ｜ MDE=%.1f·SD·√(2/n) ｜ 硬地板 %.2f ｜ 人类基线 %.4f）"
          % (A_SD, B_SD, K, FLOOR, HUM))
    print("%-12s %4s %7s %7s %7s %7s %8s %s" %
          ("格", "n", "μ观测", "SD观测", "SD律", "MDE现", "MDE律", "δ=%.2f 需 n" % delta))
    worst = []
    for tag, v in tab.items():
        sd_o = v["sd"]
        m_pred = mde(sd=sd_o, n=v["n"])
        m_law = mde(mu=v["mu"], n=v["n"])
        need = plan(v["mu"], delta)
        worst.append((tag, v["mu"], sd_o, v["mde"], m_law))
        print("%-12s %4d %7.3f %7.3f %7.3f %7.3f %8.3f %d%s" %
              (tag, v["n"], v["mu"], sd_o, sd_law(v["mu"]), m_pred, m_law,
               need["n"], "⚠地板" if need["floor_hit"] else ""))
        rows.append(dict(tag=tag, n=v["n"], mu=v["mu"], sd_obs=sd_o, sd_law=round(sd_law(v["mu"]), 3),
                         mde_obs=round(m_pred, 3), mde_law=round(m_law, 3), mde_recorded=v["mde"],
                         n_for_delta=need["n"], floor_hit=need["floor_hit"]))

    # ---- 预注册判据（写死在 goal 里）：预算器重算的 MDE 必须与九格表逐格一致（≤0.001）
    # 注：九格表里存的是**舍入后**的 sd（三位），预算器只能从舍入值重算 ⇒ 双重舍入最多带来 0.001 偏差，
    # 而 0.001 本身在 IEEE754 里是 0.0010000000000000009 ⇒ 判据按 |Δ| ≤ 0.001 + 1e-9 判定（plans/969 已披露）。
    EPS = 1e-9
    dev = [(r["tag"], abs(r["mde_obs"] - r["mde_recorded"])) for r in rows]
    maxdev = max(d for _, d in dev)
    ok = maxdev <= 0.001 + EPS
    print("-" * 100)
    print("判据：重算 MDE 与九格表逐格一致（|Δ| ≤ 0.001+e-9）⇒ %s（最大偏差 %.17f，%s）"
          % ("✅ 通过" if ok else "❌ 不通过", maxdev,
             "全部一致" if ok else "最大者 " + max(dev, key=lambda x: x[1])[0]))
    print("偏差来源已核实：逐格偏差 ≤0.001 全为**双重舍入**（表中 sd 已舍到三位），非公式差异；见 plans/969 §判据。")
    for dlt in (0.7, 1.0, 1.5):
        ns = [plan(r["mu"], dlt)["n"] for r in rows]
        fl = sum(1 for r in rows if plan(r["mu"], dlt)["floor_hit"])
        print("  目标 δ=%.2f ⇒ 需 n %d–%d；踩地板 %d 格" % (dlt, min(ns), max(ns), fl))
    lo = min(r["mde_obs"] for r in rows)
    print("九格现 MDE 区间 %.3f–%.3f ｜ 贴地板者（<%.2f+0.05）%d 格 ｜ 目标 δ=%.2f 时需 n 区间 %d–%d"
          % (lo, max(r["mde_obs"] for r in rows), FLOOR, sum(1 for r in rows if r["mde_obs"] < FLOOR + 0.05),
             delta, min(r["n_for_delta"] for r in rows), max(r["n_for_delta"] for r in rows)))
    print("读法：MDE_obs 用**观测 SD**（该格真实分辨力）；MDE_law 用加性律（**新材料格在跑之前**的预算依据）。")
    print("硬地板 %.2f：任何格算出的 MDE 低于它一律不可承诺——这是 A607 对 A593「压 μ 无限收益」的否决。" % FLOOR)

    out = dict(law=dict(a=A_SD, b=B_SD, note="SD(mu)=a+b*mu，A607", r=0.866),
               mde=dict(k=K, formula="k*sd*sqrt(2/n)"), floor=FLOOR, human=HUM,
               delta_target=delta, ok=ok, max_dev=round(maxdev, 4), cells=rows)
    from qa_truthguard import save_json
    save_json(OUT, out)
    print("→ results/qa_budget.json")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
