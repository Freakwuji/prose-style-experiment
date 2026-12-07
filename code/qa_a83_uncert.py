# -*- coding: utf-8 -*-
"""`plans/491`：`A83`/`A85` 的不确定性复核——那些"干净的空档"过不过统计关。"""
from __future__ import annotations

import math
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def wilson(k: int, n: int, z: float = 1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def newcombe(k1: int, n1: int, k2: int, n2: int):
    l1, u1 = wilson(k1, n1)
    l2, u2 = wilson(k2, n2)
    p1, p2 = k1 / n1, k2 / n2
    d = p2 - p1
    lo = d - math.sqrt((p2 - l2) ** 2 + (u1 - p1) ** 2)
    hi = d + math.sqrt((u2 - p2) ** 2 + (p1 - l1) ** 2)
    return d, lo, hi


def show(label, k1, n1, k2, n2):
    d, lo, hi = newcombe(k1, n1, k2, n2)
    sig = "显著" if (lo > 0 or hi < 0) else "**不显著**"
    print("%-34s %+6.1fpp  95%%CI [%+6.1f, %+6.1f]  %s" % (label, 100 * d, 100 * lo, 100 * hi, sig))
    return d, lo, hi


print("== 严格率：A83 的同向组 vs 反向组 ==")
same = [
    ("s3 第二题 conn1g@2400", 52, 120, 34, 120),   # 43.3 vs 28.3 -> k2=52,k1=34
]
pairs = [
    ("同向 s3 第二题 (28.3→43.3)", 34, 120, 52, 120),
    ("同向 s3 第三题 (16.7→35.0)", 20, 120, 42, 120),
    ("反向 s1 原题 (11.7→17.5)", 14, 120, 21, 120),
    ("反向 s4 三题剂量 (20.0→20.0)", 24, 120, 24, 120),
    ("反向 s4 三题 tk (20.0→20.8)", 24, 120, 25, 120),
    ("反向 s3 原题 (20.0→21.7)", 24, 120, 26, 120),
]
res = {}
for label, k1, n1, k2, n2 in pairs:
    res[label] = show(label, k1, n1, k2, n2)

print()
print("== A85：ΔC3 的 95% CI（各 120 vs 120）==")
c3pairs = [
    ("s3 第三题 @2400 (55→34)", 55, 120, 34, 120),
    ("s4 第三题 @4800 (76→59)", 76, 120, 59, 120),
    ("s4 第三题 @3600 (76→69)", 76, 120, 69, 120),
    ("s3 原题 @2400 (57→57)", 57, 120, 57, 120),
    ("s1 原题 @3600 (38→47)", 38, 120, 47, 120),
]
for label, k1, n1, k2, n2 in c3pairs:
    show(label, k1, n1, k2, n2)

print()
print("== 单臂 C3 比例的 95% CI（n=120 的固有宽度）==")
for label, k in (("47.5%", 57), ("28.3%", 34), ("63.3%", 76), ("49.2%", 59), ("31.7%", 38)):
    lo, hi = wilson(k, 120)
    print("  %-6s ⇒ [%.1f%%, %.1f%%]  宽 %.1fpp" % (label, 100 * lo, 100 * hi, 100 * (hi - lo)))

print()
print("== 判定 ==")
lo_same = min(res["同向 s3 第二题 (28.3→43.3)"][1], res["同向 s3 第三题 (16.7→35.0)"][1])
hi_rev = max(res[k][2] for k in res if k.startswith("反向"))
print("同向组 CI 下沿最低 %+.1fpp；反向组 CI 上沿最高 %+.1fpp" % (100 * lo_same, 100 * hi_rev))
print("⇒ 两组 %s" % ("可分离（同向下沿 > 反向上沿）" if lo_same > hi_rev else "**不可分离**"))
for k in res:
    if k.startswith("反向") and res[k][1] > 0:
        print("  反向组里 95%%CI 排除 0 的：%s" % k)
