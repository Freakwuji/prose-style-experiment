# -*- coding: utf-8 -*-
"""`plans/492`：剩下的每个开问题，"判定它"需要多少 calls？（零成本可行性表）"""
from __future__ import annotations

import math
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def mde(p1, n1, p2, n2, k=2.8):
    return k * math.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)


def need_n(p1, p2, k=2.8):
    """两臂等 n，令 MDE == |p2-p1| 所需的每臂 n。"""
    d = abs(p2 - p1)
    var = (p1 * (1 - p1) + p2 * (1 - p2)) * (k / d) ** 2
    return int(math.ceil(var))


CASES = [
    ("s1 原题 11.7% → conn1h@3600 17.5%", 0.117, 0.175, 120, 120),
    ("s1 原题 11.7% → conn1h@4800 20.0%", 0.117, 0.200, 120, 120),
    ("s3 原题 20.0% → conn1g@2400 21.7%", 0.200, 0.217, 120, 120),
    ("s3 Q5 4.2% → conn1g@4800 10.0%", 0.042, 0.100, 120, 120),
    ("s4 Q3 20.0% → +tk 20.8%", 0.200, 0.208, 120, 120),
    ("s2 原题 14.2% → conn1h@1200 11.7%", 0.142, 0.117, 120, 120),
]

print("%-38s %6s %8s %10s %10s" % ("配置", "Δ", "现 MDE", "需每臂 n", "需 calls"))
tot_affordable = []
for label, p1, p2, n1, n2 in CASES:
    m = mde(p1, n1, p2, n2)
    need = need_n(p1, p2)
    calls = 2 * need
    print("%-38s %5.1fpp %7.1fpp %10d %10d" % (label, 100 * abs(p2 - p1), 100 * m, need, calls))
    if calls <= 2400:
        tot_affordable.append((label, calls))

print()
print("== 反向问法：给 n=240/臂（480 calls），能判定多大的 Δ？==")
for p1, p2 in ((0.117, 0.175), (0.117, 0.200), (0.200, 0.217), (0.042, 0.100)):
    print("  基线 %.1f%%：n=240/臂 的 MDE = %.1fpp" % (100 * p1, 100 * mde(p1, 240, p2, 240)))

print()
print("== 已成立的结论（`A74`/`A76`）需要多少 n 才能复现同量级？==")
for label, p1, p2 in (("s3 Q2 26.9→41.7", 0.269, 0.417), ("s3 Q3 16.7→35.0", 0.167, 0.350)):
    print("  %-20s 需每臂 %d（%d calls）" % (label, need_n(p1, p2), 2 * need_n(p1, p2)))

print()
print("== 结论 ==")
for label, calls in tot_affordable:
    print("  可在 2400 calls 内判定：%s（%d calls）" % (label, calls))
