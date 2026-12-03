# -*- coding: utf-8 -*-
"""辅助侧 · 历史配对读数审计：A 位与 B 位是否一致（零判者调用）。

背景：R150/R151/R152 发现判者在整篇长文本上 **A/A = 100% 选 A**（饱和默认），
而 R144 在 480 字窗口上测得 A/A = 54.2%（近无偏）。两者不矛盾——默认强度可能随文本长度增长。
若如此，只用 480 字窗口的历史轮次不受污染，而用长文本的轮次可能整体虚高。

本脚本对 program_r53.json 里所有含 pick/left_is_A 的轮次，逐轮算：
  n, A 位胜率, B 位胜率, 左臂总胜率, 两例偏差(pp), 各侧翻默认次数
并给出「两侧一致」判定（两侧用 Fisher 精确检验比较）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from scipy.stats import fisher_exact

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    doc = json.loads((ROOT / "results" / "program_r53.json").read_text(encoding="utf-8"))["data"]
    rows = []
    for rnd, items in doc.items():
        picks = [v for v in items.values() if isinstance(v, dict) and v.get("pick") in ("A", "B")]
        ab = [v for v in picks if v.get("left_is_A") is True]
        ba = [v for v in picks if v.get("left_is_A") is False]
        if not ab or not ba:
            continue
        wa = sum(1 for v in ab if v["pick"] == "A")     # 左臂在 A 位胜
        wb = sum(1 for v in ba if v["pick"] == "B")     # 左臂在 B 位胜
        # 位置偏置：A 位胜率 - B 位胜率（正数=偏爱 A 位）
        _, p = fisher_exact([[wa, len(ab) - wa], [wb, len(ba) - wb]])
        plen = max((v.get("plen", 0) for v in picks), default=0)
        rows.append({"rnd": rnd, "n": len(ab) + len(ba), "ab_n": len(ab), "ba_n": len(ba),
                     "A位": wa / len(ab), "B位": wb / len(ba),
                     "bias_pp": 100 * (wa / len(ab) - wb / len(ba)), "p": p, "plen": plen,
                     "flip_right": sum(1 for v in ab if v["pick"] == "B"),
                     "flip_left": sum(1 for v in ba if v["pick"] == "B")})

    rows.sort(key=lambda r: -abs(r["bias_pp"]))
    print(f"共 {len(rows)} 轮双向读数。按 |A位-B位| 偏差排序（前 20）：")
    print(f"{'轮次':12s} {'n':>4s} {'A位胜':>7s} {'B位胜':>7s} {'偏差pp':>8s} {'Fisher p':>9s} "
          f"{'右翻':>5s} {'左翻':>5s}")
    for r in rows[:20]:
        print(f"{r['rnd']:12s} {r['n']:4d} {r['A位']:7.1%} {r['B位']:7.1%} {r['bias_pp']:+8.1f} "
              f"{r['p']:9.4f} {r['flip_right']:5d} {r['flip_left']:5d}")

    big = [r for r in rows if r["n"] >= 16]
    sig = [r for r in big if r["p"] < 0.05]
    print(f"\nn≥16 的轮次 {len(big)} 个，其中两侧显著不一致（p<0.05）的 {len(sig)} 个：")
    for r in sig:
        print(f"  {r['rnd']:12s} n={r['n']:3d} A位 {r['A位']:.1%} vs B位 {r['B位']:.1%} "
              f"（{r['bias_pp']:+.0f}pp, p={r['p']:.4f}）")
    if big:
        import statistics as st
        print(f"\n全部 n≥16 轮次：偏差中位数 {st.median(r['bias_pp'] for r in big):+.1f}pp，"
              f"显著不一致占比 {len(sig) / len(big):.0%}")

    # 左臂从未在 B 位胜的轮次 = 「反向位零翻转」，这些轮次只有默认信息
    zero = [r for r in rows if r["flip_left"] == 0 and r["ba_n"] >= 6]
    print(f"\n反向位（B 位）零翻转的轮次 {len(zero)} 个（这些轮次对「左臂胜」无可测证据）：")
    print("  " + "、".join(f"{r['rnd']}(0/{r['ba_n']})" for r in zero[:24]))

    (ROOT / "results" / "aux_audit_flip.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n→ results/aux_audit_flip.json（{len(rows)} 轮）")


if __name__ == "__main__":
    main()
