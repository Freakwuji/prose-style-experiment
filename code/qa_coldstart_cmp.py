# -*- coding: utf-8 -*-
"""冷启动逐数比对（`A618`，0 calls）：把 `plans/961` 一页纸里**手写**的九格数字，与 `results/qa_table954.json`
现算的值逐格逐列对齐。任何一格一个数不一致就退非零。

**为什么它必须进仓库**：`A618` 的冷启动演练就是用这个脚本证明「另一个目录里跑出来的是同一套数」。演练时它躺在
一次性 worktree 里、被 `.gitignore` 挡在仓库外——那正是演练自己抓到的那类缺陷（工具/文件没入库，别人克隆后无从核对）。

用法（仓库根目录，任何时候都可跑，0 calls）：
    python -X utf8 code/qa_coldstart_cmp.py            # 容差 5e-4 / 0.05pp / 0.005
    python -X utf8 code/qa_coldstart_cmp.py --strict   # 容差 0（逐字相等才过）
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DOC = os.path.join(ROOT, "plans", "961-交付一页纸v1-对外只读这页-2026-12-18.md")
JSON = os.path.join(ROOT, "results", "qa_table954.json")
HUMAN = 3.0113


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true", help="容差 0（逐字相等）")
    a = ap.parse_args()
    tol_num, tol_pct, tol_ratio = (0.0, 0.0, 0.0) if a.strict else (5e-4, 0.05, 0.005)

    if not os.path.exists(DOC):
        print("✗ 找不到 %s" % DOC)
        return 1
    doc = open(DOC, encoding="utf-8").read()
    tab = json.load(open(JSON, encoding="utf-8"))

    rows = {}
    for m in re.finditer(r"^\|\s*([a-z0-9]+)\s*\|\s*`(a_[a-z0-9_]+)`\s*\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|",
                         doc, re.M):
        rows[m.group(2)] = dict(mu=float(m.group(3)), ratio=float(m.group(4)), sd=float(m.group(5)),
                                mde=float(m.group(6)), win=float(m.group(7)), ok=float(m.group(8)))

    print("一页纸解析到 %d 格 ｜ 九格表 %d 格" % (len(rows), len(tab)))
    bad = []
    print("%-12s %7s %7s %7s %7s %7s %6s" % ("格", "μ", "SD", "MDE", "clean∧", "764-900", "×人类"))
    for tag, v in tab.items():
        r = rows.get(tag)
        if not r:
            bad.append((tag, "一页纸缺该格", None, None))
            continue
        mark = ""
        for k, tol in (("mu", tol_num), ("sd", tol_num), ("mde", tol_num),
                       ("win", tol_pct), ("ok", tol_pct)):
            if abs(r[k] - v[k]) > tol:
                bad.append((tag, k, r[k], v[k]))
                mark = " ❌"
        hum = v["mu"] / HUMAN
        if abs(r["ratio"] - round(hum, 2)) > tol_ratio:
            bad.append((tag, "ratio", r["ratio"], round(hum, 2)))
            mark = " ❌"
        print("%-12s %7.3f %7.3f %7.3f %7.1f %7.1f %6.2f%s" %
              (tag, v["mu"], v["sd"], v["mde"], v["win"], v["ok"], hum, mark))

    print("-" * 78)
    if bad:
        print("❌ 不一致 %d 处：" % len(bad))
        for b in bad:
            print("   ", b)
        return 1
    print("✅ 九格 ×（μ / SD / MDE / clean∧ / 764-900 / ×人类）全部一致（容差 5e-4 与 0.05pp / 0.005）"
          if not a.strict else "✅ 逐字相等（--strict）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
