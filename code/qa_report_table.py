# -*- coding: utf-8 -*-
"""`plans/426`：率的表格**构造器**——缺 `n` 即抛错（结构性约定，替代散文 lint）。

用法：
  python -X utf8 code/qa_report_table.py --selftest
  python -X utf8 code/qa_table_407.py            # 重渲 407 的两张表
"""
from __future__ import annotations

import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SMALL = 100


def table_rates(rows, cols, small_n=SMALL, unit="%"):
    """渲染带 `n` 列的率表。缺 n / n<=0 / 缺列 ⇒ ValueError。"""
    if not rows:
        raise ValueError("table_rates：rows 为空")
    if not cols:
        raise ValueError("table_rates：cols 为空")
    for i, r in enumerate(rows):
        if "label" not in r:
            raise ValueError("table_rates：第 %d 行缺 label" % i)
        if "n" not in r:
            raise ValueError("table_rates：第 %d 行（%s）缺 n——率的表格必须有 n（R12）" % (i, r["label"]))
        if not isinstance(r["n"], int) or r["n"] <= 0:
            raise ValueError("table_rates：第 %d 行 n=%r 非法" % (i, r["n"]))
        for c in cols:
            if c not in r.get("vals", {}):
                raise ValueError("table_rates：第 %d 行（%s）缺列 %s" % (i, r["label"], c))

    head = "| " + " | ".join(["格", "n"] + list(cols)) + " |"
    sep = "|" + "|".join(["---"] * (len(cols) + 2)) + "|"
    lines = [head, sep]
    star = []
    for r in rows:
        mark = "*" if r["n"] < small_n else ""
        if mark:
            star.append(r["label"])
        cells = [r["label"], str(r["n"]) + mark]
        for c in cols:
            v = r["vals"][c]
            cells.append(("%.1f%s" % (v, unit)) if isinstance(v, (int, float)) else str(v))
        lines.append("| " + " | ".join(cells) + " |")
    if star:
        lines.append("")
        lines.append("> 带 `*` 的格子 n<%d，为**单格读数，不可单独引用**（%s）。" % (small_n, "、".join(star)))
    return "\n".join(lines)


def selftest() -> int:
    ok = 0
    total = 0

    total += 1
    try:
        out = table_rates([{"label": "s1", "n": 200, "vals": {"a": 39.5}},
                           {"label": "s2", "n": 40, "vals": {"a": 57.5}}], ["a"])
        assert "| 格 | n | a |" in out and "40*" in out and "单格读数" in out
        ok += 1
    except Exception as e:                        # noqa: BLE001
        print("用例1 失败：%r" % e)

    total += 1
    try:
        table_rates([{"label": "x", "vals": {"a": 1.0}}], ["a"])
        print("用例2 失败：缺 n 竟未抛错")
    except ValueError as e:
        if "缺 n" in str(e):
            ok += 1
        else:
            print("用例2 失败：抛错信息不对 %r" % e)

    total += 1
    try:
        table_rates([{"label": "x", "n": 0, "vals": {"a": 1.0}}], ["a"])
        print("用例3 失败：n=0 竟未抛错")
    except ValueError:
        ok += 1

    total += 1
    try:
        table_rates([{"label": "x", "n": 10, "vals": {"b": 1.0}}], ["a"])
        print("用例4 失败：缺列竟未抛错")
    except ValueError:
        ok += 1

    print("自检 %d/%d %s" % (ok, total, "PASS" if ok == total else "**FAIL**"))
    return 0 if ok == total else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    print(__doc__)
