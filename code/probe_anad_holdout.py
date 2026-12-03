# -*- coding: utf-8 -*-
"""顶针轴的两项稳健性检查（给 plans/61 补数，不重复 probe_anad_axis 的活）。

1. **留出池漂移**：把刘慈欣窗口拆成「参考半 / 留出半」，用参考半定 P95，
   看留出半被误杀多少、阈值漂到哪。200 个窗口定出来的 2.48 是否只是拟合噪声。
2. **与「三短链」的相关性**：我在 `plans/61` §4 写了「两轴相关、不作独立证据相加」，
   这是断言，必须先算。给 Pearson 与 Spearman，并报两轴的共用窗口比例。

用法：python -X utf8 code/probe_anad_holdout.py [--n 600]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from gate_axes import CJK, MIN_CJK, WIN, axes, pct     # noqa: E402
from repetition_probe import anadiplosis                # noqa: E402

LIU = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"


def detail(text: str, n_want: int) -> list[dict]:
    """逐窗口取 {anad, three_short, n_para}。窗口口径与 gate_axes 一致。"""
    step = max(WIN, (len(text) - WIN) // max(n_want * 2, 1))
    out, i = [], 0
    while len(out) < n_want and i < len(text) - WIN:
        chunk = text[i:i + WIN]
        i += step
        if len(CJK.findall(chunk)) < MIN_CJK * WIN or chunk.count("\n") < 3:
            continue
        a = axes(chunk)
        if not a:
            continue
        n = max(len(CJK.findall(chunk)), 1)
        out.append({"anad": anadiplosis(chunk) * 1000.0 / n,
                    "three_short": a["three_short"], "n_para": a["n_para"]})
    return out


def pearson(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = (sum((x - mx) ** 2 for x in xs)) ** 0.5
    dy = (sum((y - my) ** 2 for y in ys)) ** 0.5
    return num / max(dx * dy, 1e-12)


def rank(v: list[float]) -> list[float]:
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    for pos, i in enumerate(order):
        r[i] = float(pos)
    return r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=600, help="抽多少个窗口（对半拆）")
    ap.add_argument("--json", default="results/anad_holdout.json")
    a = ap.parse_args()

    text = LIU.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    rows = detail(text, a.n)
    if len(rows) < 100:
        raise SystemExit("!! 只取到 %d 个窗口，语料或口径有问题" % len(rows))

    half = len(rows) // 2
    ref, hold = rows[:half], rows[half:half * 2]
    ref_v = [r["anad"] for r in ref]
    hold_v = [r["anad"] for r in hold]
    thr = pct(ref_v, .95)
    rej = sum(1 for x in hold_v if x > thr) / len(hold_v)

    print("窗口数：参考 %d / 留出 %d（每窗 %d 字）" % (len(ref), len(hold), WIN))
    print("参考半 P95 = %.2f   留出半 P95 = %.2f   漂移 %+.2f" % (
        thr, pct(hold_v, .95), pct(hold_v, .95) - thr))
    print("留出半误杀率（> 参考 P95）= %.1f%%   （1c 通过线单池 ≤10%%）" % (rej * 100))
    print("参考半 P50 = %.2f / P90 = %.2f；留出半 P50 = %.2f / P90 = %.2f" % (
        pct(ref_v, .5), pct(ref_v, .9), pct(hold_v, .5), pct(hold_v, .9)))

    xs = [r["anad"] for r in rows]
    ys = [r["three_short"] for r in rows]
    r_pear = pearson(xs, ys)
    r_spear = pearson(rank(xs), rank(ys))
    both = sum(1 for r in rows if r["anad"] > thr and r["three_short"] > pct(ys, .95))
    print("\n顶针 × 三短链（同一批 %d 个窗口）：" % len(rows))
    print("  Pearson r = %.3f   Spearman ρ = %.3f" % (r_pear, r_spear))
    print("  两轴同时超各自 P95 的窗口：%d 个（占 %.1f%%）" % (both, 100.0 * both / len(rows)))

    out = {"n": len(rows), "ref": len(ref), "hold": len(hold),
           "thr_ref_p95": thr, "hold_p95": pct(hold_v, .95), "hold_reject": rej,
           "pearson": r_pear, "spearman": r_spear, "both_over_p95": both}
    (ROOT / a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
