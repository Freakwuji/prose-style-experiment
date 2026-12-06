# -*- coding: utf-8 -*-
"""待答问题的功效/成本表（只读，零调用）。

对每个开放问题，用既有**点估计**当"要判出的效应量"，反算所需 n：
  · 连续量：MDE = 2.8·√(2·SD²/n)  ⇒  n = 2·(2.8·SD/MDE)²
  · 比例量：MDE = 2.8·√(2·p(1−p)/n) ⇒  n = 2·(2.8)²·p(1−p)/MDE²

再按今晚实测吞吐（约 4.4 份/分钟，含 429 退避）折算墙钟时间。
"""
from __future__ import annotations

import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# plans/315：每臂批内 SD 中位（48 臂）
SD = {"len": 162.6, "O3c": 16.09, "S1": 35.08, "C2": 79.6, "C": 1.73, "Bc": 2.60, "ci": 30.89}
RATE = 4.4  # 份/分钟（今晚 P34：240 份 ≈ 55 分钟）


def n_cont(axis: str, effect: float) -> float:
    return 2 * (2.8 * SD[axis] / abs(effect)) ** 2


def n_prop(p: float, effect: float) -> float:
    return 2 * (2.8 ** 2) * p * (1 - p) / (effect ** 2)


def show(label, n, note=""):
    mins = n * 2 / RATE          # 两臂，每臂 n
    print("%-46s %7.0f %9.1f h  %s" % (label, n, mins / 60, note))


print("待答问题 → 每臂所需 n（80% 功效，α=0.05 双边，两臂设计）\n")
print("%-46s %7s %11s  %s" % ("问题 / 要判出的效应", "n/臂", "墙钟(两臂)", "备注"))

show("repeatname 抬 O3c（+2.2，SD 16.09）", n_cont("O3c", 2.2), "plans/339 合并值")
show("repeatname 抬 O3c（+3.15，7 键点估计）", n_cont("O3c", 3.15), "")
show("O3c 单场景效应（+3.4，最弱的场景 4）", n_cont("O3c", 3.4), "plans/334")
show("dense 的 len 效应（−185，SD 162.6）", n_cont("len", 185), "已远超功效，n=30 也够")
show("long2 的 len 效应（+22，场景 4 点估计）", n_cont("len", 22), "**已判：不可行**")
show("long2 的 len 效应（+50，乐观）", n_cont("len", 50), "")
show("C3==0 率差 10pp（p≈0.60）", n_prop(0.60, 0.10), "56.7% → 66.7%")
show("C3==0 率差 20pp（p≈0.60）", n_prop(0.60, 0.20), "56.7% → 76.7%（=人类）")
show("干净稿率差 12pp（p≈0.39）", n_prop(0.39, 0.12), "33.3% → 45%")
show("三档严格率差 10pp（p≈0.25）", n_prop(0.25, 0.10), "25% → 35%")
show("三档严格率差 17pp（p≈0.25）", n_prop(0.25, 0.17), "25% → 42%（=人类）")

print("\n参照：`plans/290` 算过「判干净稿 222 份/臂」；本表按今晚实测吞吐折算墙钟。")
print("吞吐取自今晚 P34：240 份 / 55 分钟 ≈ 4.4 份/分钟（含 429 退避，未换 key、未降 n）。")
