# -*- coding: utf-8 -*-
"""R101（零 API）：数字自审 —— 把备忘/小结里的关键读数从原始记录重算，与文档值逐条比对。

任何一条不一致都会打印 FAIL，便于在发布前发现"文档写了但数据不支持"的情况。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

STORE = ROOT / "results" / "program_r53.json"
DATA = json.loads(STORE.read_text(encoding="utf-8"))["data"]

# (轮次, 标签, 期望左臂胜率, 容差, 说明)
EXPECT = [
    ("R43", "L", 0.844, 0.03, "r44 vs t（L）"),
    ("R44", "L", 0.938, 0.03, "r44 vs c（L）"),
    ("R48", "L", 0.812, 0.03, "r44 vs t 换窗口（L）"),
    ("R56", "L", 0.812, 0.03, "r44 vs t n=64（L）"),
    ("R45", "H", 0.208, 0.03, "real vs r44（H，real 侧胜率）"),
    ("R51", "L", 0.958, 0.03, "real vs r44（L）"),
    ("R61", "L", 0.833, 0.04, "real vs d（L）"),
    ("R68", "L", 0.675, 0.04, "d_uneven vs d"),
    ("R70d", "L", 0.650, 0.04, "d_spec vs d"),
    ("R70u", "L", 0.500, 0.05, "d_spec vs d_uneven"),
    ("R73", "L", 0.844, 0.04, "d_uneven vs r44"),
    ("R72", "L", 0.792, 0.04, "real vs d_uneven"),
    ("R57", "L", 0.312, 0.05, "r44 vs d（r44 侧胜率）"),
    ("R58", "L", 0.812, 0.04, "r44 vs q"),
    ("R85", "Q", 0.750, 0.05, "刘 vs 王（问刘）"),
    ("R86w", "Q", 0.333, 0.05, "刘 vs 王（问王，刘侧胜率）"),
    ("R96adu", "Q", 0.583, 0.06, "d_uneven vs 王（问刘）"),
    ("R96ar44", "Q", 0.250, 0.06, "r44 vs 王（问刘）"),
    ("R97du", "Q", 1.000, 0.02, "d_uneven vs 王（H）"),
    ("R98H2", "Q", 0.455, 0.06, "r44 vs 刘片段（不是AI生成）"),
]


def estimate(rnd: str, frame: str | None):
    recs = {k: v for k, v in DATA.get(rnd, {}).items() if k != "summary" and isinstance(v, dict)}
    aw = an = bw = bn = 0
    for k, v in recs.items():
        if frame and f"|{frame}|" not in k:
            continue
        p = v.get("pick")
        if p not in ("A", "B"):
            continue
        la = v.get("left_is_A", True)
        won = (p == "A") if la else (p == "B")
        if la:
            an += 1; aw += won
        else:
            bn += 1; bw += won
    n = an + bn
    if not n or not an or not bn:
        return None, n, (aw, an, bw, bn)
    return ((aw / an) + (bw / bn)) / 2, n, (aw, an, bw, bn)


fails = 0
print(f"{'轮次':<9}{'标签':<5}{'重算':>7}{'文档':>7}{'n':>5}  结果  说明")
for rnd, frame, want, tol, note in EXPECT:
    est, n, sides = estimate(rnd, frame)
    if est is None:
        print(f"{rnd:<9}{frame:<5}{'—':>7}{want:>7.3f}{n:>5}  FAIL  无数据/单侧（{sides}）")
        fails += 1
        continue
    ok = abs(est - want) <= tol
    fails += 0 if ok else 1
    print(f"{rnd:<9}{frame:<5}{est:>7.3f}{want:>7.3f}{n:>5}  {'PASS' if ok else 'FAIL'}  {note}")

print(f"\n合计 {len(EXPECT)} 条，FAIL {fails} 条。")
sys.exit(0 if fails == 0 else 1)
