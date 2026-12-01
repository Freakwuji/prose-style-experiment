# -*- coding: utf-8 -*-
"""回溯统计：BF₁₀ 证据强度表 + D 的 bootstrap CI（零生成）。

两件事都是外部信源点名要的：
1. `10` §六：不要逐轮报裸 p 值，改报 **BF₁₀**（Beta(1,1) 对 p=0.5）。
   本项目 R1–R11 应整体降级为探索性（Holm m=8 → 0.00625；m=12 → 0.00417）。
2. `10` §六之二 / `11` §一.6：Eder 2015 给的 Delta 稳定下限是 **2,500–5,000 词**，
   本项目每份 800–1300 汉字 ≈ 500–750 词，**只有下限的 1/5–1/10**。
   所以臂间比较不能报显著性，只能报点估计 + CI，且**以 CI 重叠为准**。

BF₁₀（Beta 二项，均匀先验）：BF₁₀ = [1/(n+1)] / [C(n,k)·0.5ⁿ]
  自检：n=12,k=9 → 1.43；k=10 → 4.77；k=11 → 26.3；k=12 → 315（与外部信源给的数一致才算没算错）。

用法：python code/retro_stats.py
产出：results/retro_stats.json
"""
from __future__ import annotations

import json
import sys
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def bf10(k: int, n: int, p0: float = 0.5) -> float:
    """Savage–Dickey（Beta(1,1) 先验）对点先验 p0。"""
    marg_h1 = 1.0 / (n + 1)
    marg_h0 = comb(n, k) * (p0 ** k) * ((1 - p0) ** (n - k))
    return marg_h1 / marg_h0


def interp(bf: float) -> str:
    if bf < 1:
        return "支持虚无"
    if bf < 3:
        return "几乎无证据"
    if bf < 10:
        return "弱"
    if bf < 30:
        return "较强"
    if bf < 100:
        return "强"
    return "极强"


def boot_ci(xs, n_boot: int = 20000, seed: int = 20261201):
    import random
    rng = random.Random(seed)
    m = sum(xs) / len(xs)
    B = []
    for _ in range(n_boot):
        s = [rng.choice(xs) for _ in xs]
        B.append(sum(s) / len(s))
    B.sort()
    return m, B[int(0.025 * n_boot)], B[int(0.975 * n_boot)]


ROUNDS = [
    # (轮次, 臂, 命中, 试验数, 说明)
    ("R6b", "D vs A", 1, 12, "选 D 的比例；1/12 表示判者几乎一致避开 D"),
    ("R7", "E vs A", 9, 12, ""),
    ("R8", "F vs E", 6, 12, ""),
    ("R9", "G vs F", 6, 12, ""),
    ("R10", "H vs G", 6, 12, ""),
]


def main() -> int:
    print("=" * 92)
    print("一、BF₁₀ 证据强度（Beta(1,1) 对 p=0.5）——同一批数据，比裸 p 值能说明问题")
    print("=" * 92)
    print(f"{'轮':<6}{'比较':<10}{'k/n':>8}{'p(二项)':>10}{'BF₁₀':>10}  解读")
    out = {}
    for rnd, cmp_, k, n, note in ROUNDS:
        b = bf10(k, n)
        p = min(1.0, sum(comb(n, i) for i in range(n + 1)
                         if comb(n, i) * 0.5 ** n <= comb(n, k) * 0.5 ** n) * 0.5 ** n)
        out[rnd] = {"k": k, "n": n, "bf10": round(b, 3), "binomial_p": round(p, 4)}
        print(f"{rnd:<6}{cmp_:<10}{f'{k}/{n}':>8}{p:>10.4f}{b:>10.2f}  {interp(b)}")
    print(f"\n自检：9/12 应为 1.43、10/12 4.77、11/12 26.3、12/12 315 "
          f"→ 实算 {bf10(9,12):.2f} / {bf10(10,12):.2f} / {bf10(11,12):.2f} / {bf10(12,12):.0f}")
    print(f"\nR11 三选一：24/24 对 1/3 → BF₁₀ = {bf10(24, 24, 1/3):.3g}（极强，但 `check_packet_symmetry` 查出 21 处不对称，")
    print("  证据指向的是「包不平」而不是「文风」——结论降级为未排除泄漏的观察）")

    print("\n" + "=" * 92)
    print("二、D 的 bootstrap CI（场景级重采样；Eder 下限 2500 词，本项目 500–750 词）")
    print("=" * 92)
    try:
        from batch import delta
        from calibrate_stratum import build_pools
        from metrics import n_chars
        pools = build_pools()
        p = pools["Q0"]
    except Exception as e:                                     # pragma: no cover
        print(f"!! 无法加载 Delta 池：{e}")
        return 1

    def arm_vals(batch: str, arm: str) -> dict[str, float]:
        d = {}
        for q in sorted((RES / f"samples_{batch}").glob(f"s*{arm.lower()}.md")):
            t = q.read_text(encoding="utf-8", errors="replace")
            d[q.stem] = delta(t, p["vocab"], p["mu"], p["sd"])
        return d

    arms = {}
    for batch, arm in (("r6", "A"), ("r6", "D"), ("r7", "E"), ("r8", "F"), ("r9", "G"), ("r10", "H")):
        v = arm_vals(batch, arm)
        if v:
            arms[f"{batch}-{arm}"] = v
    print(f"{'臂':<8}{'n':>3}{'D 均值':>9}{'95%CI':>20}")
    cis = {}
    for name, v in arms.items():
        vals = list(v.values())
        m, lo, hi = boot_ci(vals)
        cis[name] = {"n": len(vals), "mean": round(m, 3), "ci": [round(lo, 3), round(hi, 3)]}
        print(f"{name:<8}{len(vals):>3}{m:>9.3f}   [{lo:.3f}, {hi:.3f}]")
    print("\n臂间差落在对方 CI 内 = 不可区分：")
    pairs = [("r7-E", "r8-F"), ("r8-F", "r9-G"), ("r9-G", "r10-H"), ("r6-A", "r7-E")]
    for a, b in pairs:
        if a not in arms or b not in arms:
            continue
        d = sum(arms[a].values()) / len(arms[a]) - sum(arms[b].values()) / len(arms[b])
        overlap = not (cis[a]["ci"][1] < cis[b]["ci"][0] or cis[b]["ci"][1] < cis[a]["ci"][0])
        print(f"  {a} − {b} = {d:+.3f}  {'CI 重叠 → 不可区分' if overlap else 'CI 不重叠'}")
    out["d_cis"] = cis
    (RES / "retro_stats.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    print(f"\n写入 {RES / 'retro_stats.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
