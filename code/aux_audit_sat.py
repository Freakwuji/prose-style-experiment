# -*- coding: utf-8 -*-
"""辅助侧 · 饱和校正：把历史双向读数按「取未饱和一侧」重估（零判者调用）。

原理：若判者在某一侧已饱和（0% 或 100%），该侧无法再反映内容差异——
内容优势在这侧被天花板/地板截断。此时**另一侧**才是无截断的估计。
而「两侧取平均」在天花板情形下会把效应缩水一半、在存在默认的一侧会虚增，
所以本脚本给出三列：原口径（两侧平均）、饱和校正口径、以及结论是否翻转。

判据：校正前后在 5% 水平上的显著性结论不一致 ⇒ 该轮标「结论不稳」。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
EPS = 1e-9


def sat(x: float) -> bool:
    return x <= EPS or x >= 1 - EPS


def main() -> None:
    doc = json.loads((ROOT / "results" / "program_r53.json").read_text(encoding="utf-8"))["data"]
    rows = []
    for rnd, items in doc.items():
        picks = [v for v in items.values() if isinstance(v, dict) and v.get("pick") in ("A", "B")]
        ab = [v for v in picks if v.get("left_is_A") is True]
        ba = [v for v in picks if v.get("left_is_A") is False]
        if len(ab) < 4 or len(ba) < 4:
            continue
        wa = sum(1 for v in ab if v["pick"] == "A")
        wb = sum(1 for v in ba if v["pick"] == "B")
        pa, pb = wa / len(ab), wb / len(ba)
        agg = (wa + wb) / (len(ab) + len(ba))
        # 校正：优先用未饱和的一侧
        if sat(pa) and not sat(pb):
            est, side = pb, "B"
        elif sat(pb) and not sat(pa):
            est, side = pa, "A"
        elif sat(pa) and sat(pb):
            est, side = (pa + pb) / 2, "两侧皆饱和"
        else:
            est, side = agg, "两侧均未饱和"
        n_eff = len(ba) if side == "B" else (len(ab) if side == "A" else len(ab) + len(ba))
        k_eff = round(est * n_eff)
        p_new = binomtest(k_eff, n_eff, .5).pvalue
        p_old = binomtest(round(agg * (len(ab) + len(ba))), len(ab) + len(ba), .5).pvalue
        flipped = (p_old < .05) != (p_new < .05)
        rows.append({"rnd": rnd, "n": len(ab) + len(ba), "agg": float(agg), "est": float(est), "side": side,
                     "n_eff": n_eff, "p_old": float(p_old), "p_new": float(p_new), "flipped": bool(flipped),
                     "delta_pp": float(100 * (est - agg))})

    sat_rounds = [r for r in rows if r["side"] in ("A", "B")]
    print(f"双向轮次 {len(rows)}；其中有一侧饱和可校正的 {len(sat_rounds)} 个。")
    flips = [r for r in sat_rounds if r["flipped"]]
    print(f"校正后结论翻转（5% 水平）的 {len(flips)} 个：\n")
    print(f"{'轮次':12s} {'n':>4s} {'原读数':>7s} {'校正后':>7s} {'取哪侧':>8s} {'Δpp':>7s} "
          f"{'p原':>8s} {'p新':>8s}")
    for r in sorted(flips, key=lambda x: x["p_old"]):
        print(f"{r['rnd']:12s} {r['n']:4d} {r['agg']:7.1%} {r['est']:7.1%} {r['side']:>8s} "
              f"{r['delta_pp']:+7.1f} {r['p_old']:8.4f} {r['p_new']:8.4f}")

    print("\n幅度被大幅高估（校正后下降 >15pp）但未翻转的轮次：")
    shrunk = [r for r in sat_rounds if r["delta_pp"] < -15 and not r["flipped"]]
    for r in sorted(shrunk, key=lambda x: x["delta_pp"])[:12]:
        print(f"  {r['rnd']:12s} {r['agg']:.1%} → {r['est']:.1%}（{r['delta_pp']:+.0f}pp，取{r['side']}侧）")

    # 站得住的锚点：两侧均未饱和且 A/B 差异小
    ok = [r for r in rows if r["side"] == "两侧均未饱和"]
    print(f"\n两侧均未饱和 ⇒ 原口径可用：{len(ok)} 个轮次（含核心锚点？）")
    key = ("R44", "R51", "R61", "R72", "R104", "R107R_d", "R85", "R105a", "R112S", "R114H", "R120")
    for r in rows:
        if r["rnd"] in key:
            tag = "✅可用" if r["side"] == "两侧均未饱和" else f"⚠需校正（取{r['side']}侧）"
            print(f"  {r['rnd']:12s} 原 {r['agg']:.1%}（n={r['n']}）→ 校正 {r['est']:.1%}"
                  f"（n_eff={r['n_eff']}）  {tag}")

    (ROOT / "results" / "aux_audit_sat.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ results/aux_audit_sat.json（{len(rows)} 轮）")


if __name__ == "__main__":
    main()
