# -*- coding: utf-8 -*-
"""Tier-1 自动审计：用 **L 带（目标作者刘慈欣）** 的 200 个非重叠窗口做闸门（0 判者成本）。

为什么要有这一层：
  可靠性复判证明判读噪声底 ≈ ±19pp，臂间真实差异 ≲10pp。用判者做臂间分辨是浪费预算。
  「是否落在带内」不需要判者，秒级可算——所以先筛，过了才准花判者钱。

## 2026-12-02 口径整改（M-A）
本文件原先把 200 个窗口称作「人类基线」，并把口径写成七轴就地实现，与另外两处不一致。
按 `plans/00-goal.md` §V3.1/§V3.3，现在：
  · 带子改称 **L 带**——200 个窗口全部来自刘慈欣一人，它回答「像不像他」，**不回答「像不像人」**；
    要把「像不像人」必须用 H 带（`code/build_bands.py` 建的 何夕+王晋康 带）；
  · 轴实现统一到 `code/gate_axes.py`，本文件只 import，不再自带一份；
  · 窗口改**非重叠**（旧 `step=400` 与 1000 字窗重叠 60%，有效独立样本 ≈105 而非 200）；
  · 旧实现保留为 `LEGACY_axes`，仅用于 `code/check_axes_unified.py` 量化整改前后的分叉
    （实测 5/7 根轴曾不一致，最大差 段均长 32.4、≤4字句% 13.0、引号% 8.5）。

**旧版基于 step=400 + 本地口径的审计数字一律作废**，需要复算的按本文件重跑。

七根轴（`gate_axes.TIER1_AXES`）：段数、段均长、逗号/句、句长CV、≤4字句占比、引号%、明喻/千字

第 5 根轴（≤4 字句占比）是 R21 之后补的，理由见 plans/20 §5：
  M6 靠「独立的两三个字短句」把句长 CV 抬进带内，Tier-1 六轴全过，
  但判者按 3/16 判负——因为人类语料里 ≤4 字独立句的中位占比是 **0%**（P90 8.3%），
  M6 却做到 18.8%。单看 CV 会奖励人类不写的东西。

用法：python code/audit_tier1.py [batch:arm ...]
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from make_r6_batch import SRC_DIR, clean                      # noqa: E402,F401
import gate_axes as G                                          # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

CORPUS = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
SIM = re.compile(r"像|仿佛|宛如|如同|似的|犹如|恍如|好似")
SENT = re.compile(r"(?<=[。！？])")
WIN = G.WIN

AX = G.TIER1_AXES
NAME = {a: G.AXIS_CN[a] for a in AX}

#: 唯一口径。要报轴值只能走这里（`code/gate_axes.py`）。
axes = G.axes
pct = G.pct


def LEGACY_axes(text: str) -> dict[str, float] | None:
    """**已作废**的旧实现，只用于 `check_axes_unified.py` 量化分叉。

    与 `gate_axes.axes()` 的三处差别：句子长度用含标点的 `len()`；引号只认 `“”`；
    `≤4字句` 剥掉引号后按 `len()` 计。实测同一窗口 段均长 最多差 32.4。
    """
    t = re.sub(r"\s", "", text)
    if not re.search(r"[\u4e00-\u9fa5]", t):
        return None
    paras = [p for p in re.split(r"\n\s*\n|\n", text) if len(re.sub(r"\s", "", p)) >= 10]
    sents = [s for s in SENT.split(t) if s]
    if len(paras) < 2 or len(sents) < 5:
        return None
    body = sents[1:-1]
    L = [len(s) for s in sents]
    n = len(t)
    q = sum(len(m) for m in re.findall(r"“([^”]{0,4000})”", t))
    flat = [len(re.sub(r"[“”]", "", s)) for s in body]
    return {
        "para_mean": n / len(paras),
        "n_para": float(len(paras)),
        "comma_per_sent": sum(s.count("，") for s in sents) / len(sents),
        "sent_cv": st.pstdev(L) / st.mean(L),
        "quote_pct": q * 100 / n,
        "sim_per1k": len(SIM.findall(t)) * 1000 / n,
        "short4_pct": 100 * sum(1 for x in flat if x <= 4) / (len(flat) or 1),
    }


def human_windows(n_want: int = 200) -> list[dict[str, float]]:
    """L 带窗口：全文均匀、**互不重叠**（旧版 step=400 与窗宽 1000 重叠 60%）。"""
    return G.sample_windows(G.read_any(CORPUS), n_want)


def arm_rows(batch: str, arm: str) -> list[dict[str, float]]:
    d = ROOT / "results" / f"samples_{batch}"
    rows = []
    for p in sorted(d.glob(f"s*{arm}*.md")):
        a = axes(p.read_text(encoding="utf-8", errors="replace"))
        if a:
            rows.append(a)
    return rows


def main() -> int:
    arms = sys.argv[1:] or ["r7:e", "r14:m1", "r14:m2", "r16:m3", "r17:m4",
                            "r18:m5", "r15:p0", "r21:m6"]
    H = human_windows()
    if len(H) < 100:
        print(f"!! 只抽到 {len(H)} 个窗口，样本不足")
        return 1
    band = {a: (pct([h[a] for h in H], .1), pct([h[a] for h in H], .5), pct([h[a] for h in H], .9))
            for a in AX}
    print(f"L 带（目标作者：刘慈欣）：{len(H)} 个 {WIN} 字窗口，全文均匀、互不重叠")
    print("ℹ 这是 L 带，回答「像不像他」；要回答「像不像人」须用 H 带（code/build_bands.py）\n")
    print(f"{'轴':<10}{'P10':>9}{'中位':>9}{'P90':>9}{'σ':>8}")
    for a in AX:
        lo, md, hi = band[a]
        print(f"{NAME[a]:<10}{lo:>9.2f}{md:>9.2f}{hi:>9.2f}{st.pstdev([h[a] for h in H]):>8.2f}")

    print(f"\n{'臂':<12}" + "".join(f"{NAME[a]:>11}" for a in AX) + f"{'过审':>8}{'均|z|':>7}")
    scored = []
    for spec in arms:
        batch, arm = spec.split(":")
        R = arm_rows(batch, arm)
        if not R:
            print(f"{spec:<12} 无样本")
            continue
        m = {a: st.mean(r[a] for r in R) for a in AX}
        sig = {a: (st.pstdev([h[a] for h in H]) or 1e-9) for a in AX}
        cells, ok, zs = "", 0, []
        for a in AX:
            lo, md, hi = band[a]
            z = (m[a] - md) / sig[a]
            zs.append(abs(z))
            inside = lo <= m[a] <= hi
            ok += inside
            cells += f"{m[a]:>10.2f}{'✓' if inside else '✗'}"
        mz = st.mean(zs)
        scored.append((mz, spec, ok))
        print(f"{spec:<12}{cells}{ok:>6}/{len(AX)}{mz:>7.2f}")
    if scored:
        scored.sort()
        print("\n按均|z| 排序：" + " < ".join(f"{s}({mz:.2f})" for mz, s, _ in scored))
    print("（✓ = 该轴均值落在 L 带 P10–P90；✗ = 出带。均|z| 越小越贴中位）")
    print("⚠ P10–P90 只作诊断：按 §V3.2 1b，通过线是 KS p>0.05 且中位落 P25–P75。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
