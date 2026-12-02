# -*- coding: utf-8 -*-
"""1b 保形：把 N6 系的 13 轴读数与作者 L 带窗口比 KS，并看中位是否落在 P25–P75。

判据原文（plans/00-goal）：1b 保形 = KS p>0.05 且中位数落在 P25–P75。
**这一段从来没对 N6 施加过**（plans/31 §8.5 第 ④ 条点明）。本脚本只算数。

用法：
    python code/gate1b.py samples_r36 samples_r38      # N6
    python code/gate1b.py samples_r39                  # 盲写
只读。
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from gate_axes import axes  # noqa: E402
from gate_calibration import author_windows, ks_2samp  # noqa: E402

BANDS = ROOT / "results" / "h_band_windows.json"


def main() -> int:
    dirs = sys.argv[1:] or ["samples_r36", "samples_r38"]
    # 作者集合窗（h_band_windows.json 只存了 H 带三人，L 带要从语料现算）
    L = author_windows(120)
    keys = list(L[0])
    mine = []
    for d in dirs:
        for p in sorted((ROOT / "results" / d).glob("*.md")):
            a = axes(p.read_text(encoding="utf-8-sig"))
            if a:
                mine.append(a)
    if not mine:
        print("没有样本")
        return 1

    def q(vals, f):
        vals = sorted(vals)
        k = (len(vals) - 1) * f
        lo, hi = int(k), min(int(k) + 1, len(vals) - 1)
        return vals[lo] + (vals[hi] - vals[lo]) * (k - lo)

    print(f"我的样本 n={len(mine)}  作者 L 窗口 n={len(L)}  （{'+'.join(dirs)}）\n")
    print(f"{'轴':20s} {'KS-D':>6s} {'p':>7s} {'我的中位':>9s} {'L P25–P75':>15s}  判定")
    ok = 0
    for k in keys:
        xs = [m[k] for m in mine if k in m]
        ys = [w[k] for w in L]
        if len(xs) < 2:
            continue
        d_stat, p = ks_2samp(xs, ys)[:2]
        med = st.median(xs)
        p25, p75 = q(ys, .25), q(ys, .75)
        inside = p25 <= med <= p75
        good = (p > 0.05) and inside
        ok += good
        print(f"{k:20s} {d_stat:6.3f} {p:7.3f} {med:9.2f} "
              f"[{p25:7.2f},{p75:7.2f}]  {'OK' if good else ('中位出带' if p > .05 else 'KS 拒')}")
    print(f"\n1b 通过 {ok}/{len(keys)} 轴。判据要求「KS p>0.05 且中位落 P25–P75」——按轴逐条判。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
