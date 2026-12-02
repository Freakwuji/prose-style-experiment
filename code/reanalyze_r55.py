# -*- coding: utf-8 -*-
"""R35（零 API）：历史 2AFC 结果的位置偏置重算。

方法：凡记录里带 `flipped` 的，`left_won = (letter=='A') == (not flipped)`；
按左臂所在位置分侧统计，再取两侧平均得到**位置校正估计**。
与当年报的原始比例对比，标出"结论会变"的项。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FILES = [
    ("R7 B1/B2 段落结构", "results/judge_r30.json"),
    ("R8 B2 功效扩展", "results/judge_r31.json"),
    ("R11 换框架 F0–F2", "results/judge_r34.json"),
    ("R12 P1/P2 最大对比", "results/judge_r35.json"),
    ("R13 锚定三元组", "results/judge_r36.json"),
]


def left_won(rec: dict) -> bool | None:
    letter = rec.get("letter") or rec.get("pick")
    if letter not in ("A", "B"):
        return None
    flip = rec.get("flipped")
    if flip is None:
        flip = not rec.get("left_is_A", True)      # left_is_A=True → 未翻转
    return (letter == "A") == (not flip)


def main() -> int:
    print(f"{'轮次':<20}{'n':>4}{'B位占':>7}{'A位胜':>9}{'B位胜':>9}{'校正':>8}{'原始':>8}  判定")
    for name, rel in FILES:
        p = ROOT / rel
        if not p.exists():
            print(f"{name:<20} 缺失 {rel}")
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        ans = doc.get("answers") or {}
        aw = an = bw = bn = raw = 0
        for rec in ans.values():
            if not isinstance(rec, dict):
                continue
            w = left_won(rec)
            if w is None:
                continue
            flip = rec.get("flipped")
            if flip is None:
                flip = not rec.get("left_is_A", True)
            raw += w
            if flip:
                bn += 1
                bw += w
            else:
                an += 1
                aw += w
        n = an + bn
        if not n:
            print(f"{name:<20} 无可解析记录（{len(ans)}）")
            continue
        est = ((aw / an) if an else 0) + ((bw / bn) if bn else 0)
        est = est / ((bool(an) + bool(bn)) or 1)
        flag = ""
        if an and bn:
            gap = abs(aw / an - bw / bn)
            if gap >= .25:
                flag = f"⚠ 两侧差 {gap:.0%}"
        print(f"{name:<20}{n:>4}{bn/n:>7.0%}{aw/an if an else 0:>9.0%}"
              f"{bw/bn if bn else 0:>9.0%}{est:>8.0%}{raw/n:>8.0%}  {flag}")
    print("\nA位胜/B位胜 = 左臂在 A 位（不利位）/ 在 B 位（有利位）时的胜率。")
    print("校正 = 两侧平均值（抵消位置偏置）；原始 = 当年直接报的比例。")
    print("两侧差 ≥25% 说明该轮受位置偏置明显影响，校正值与原始值不可互换。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
