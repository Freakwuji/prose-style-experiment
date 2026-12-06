# -*- coding: utf-8 -*-
"""`plans/417`：R1 的**运行期约定**——报告位置必须同时给出中位与均值。

`415`/`416` 证明"扫文本"和"静态扫代码"都抓不住 R1。本模块是第三条路：
**不检查，而是让"只报一种统计量"在接口上做不到。**

用法：
    from qa_report_pair import pair
    print(pair("edge_cv", n, med, mean, hw=hw))   # 缺任一 ⇒ 抛 ValueError

    python -X utf8 code/qa_report_pair.py --selftest
"""
from __future__ import annotations

import math
import sys

DIGITS = 3


def _bad(v) -> bool:
    return v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v)))


def pair(label: str, n: int, med, mean, hw=None, digits: int = DIGITS, unit: str = "") -> str:
    """返回「中位 x（CI 半宽 y）／均 z」的一行；**任一统计量缺失即抛错**（R1 的硬约束）。"""
    if _bad(med) or _bad(mean):
        raise ValueError("R1：%s 必须同时给出中位与均值（med=%r, mean=%r）" % (label, med, mean))
    core = "%s n=%d 中位 %.*f%s ／ 均 %.*f%s" % (label, n, digits, med, unit, digits, mean, unit)
    if hw is not None and not _bad(hw):
        core += "（中位 95%%CI ±%.*f）" % (digits, hw)
    return core


def pair_pp(label: str, n: int, med, mean, digits: int = 1) -> str:
    """百分点口径（达标率类）；同样强制两者。"""
    if _bad(med) or _bad(mean):
        raise ValueError("R1：%s 必须同时给出中位与均值" % label)
    return "%s n=%d 中位 %.*f%% ／ 均 %.*f%%" % (label, n, digits, med, digits, mean)


def selftest() -> int:
    ok = 0
    cases = [
        ("正常", lambda: pair("x", 10, 0.4, 0.45), True),
        ("缺均值", lambda: pair("x", 10, 0.4, None), False),
        ("缺中位", lambda: pair("x", 10, None, 0.45), False),
        ("NaN", lambda: pair("x", 10, 0.4, float("nan")), False),
        ("带半宽", lambda: pair("x", 10, 0.4, 0.45, hw=0.02), True),
        ("pp", lambda: pair_pp("率", 40, 57.5, 59.0), True),
        ("pp 缺", lambda: pair_pp("率", 40, 57.5, None), False),
    ]
    for name, fn, should_ok in cases:
        try:
            out = fn()
            good = should_ok
            print("  %-8s 产出：%s  %s" % (name, out, "PASS" if good else "**应抛错却没抛**"))
        except ValueError as e:
            good = not should_ok
            print("  %-8s 抛错：%s  %s" % (name, e, "PASS" if good else "**不该抛**"))
        ok += good
    print("\n自检 %d/%d" % (ok, len(cases)))
    return 0 if ok == len(cases) else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    print(pair("示例轴", 200, 0.385, 0.390, hw=0.008))
    print(pair_pp("示例率", 40, 57.5, 59.0))
