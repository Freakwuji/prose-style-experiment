# -*- coding: utf-8 -*-
"""acc 可比性检查器：**两个批次的绝对准确率能不能相减**。

§6 第 12 条写的四条条件是：同参照作者窗池 + 同窗数 + 同判官 + 同基座文本。
这个脚本把那条规则变成机器可查的东西——不是解释，是拒绝：

    python -X utf8 code/qq_acc_compare.py P153 P163      # 判这两批行不行
    python -X utf8 code/qq_acc_compare.py --all          # 打印全部指纹

判定规则（任一不满足即 UNCOMPARABLE，只允许比较 Δ 的方向，不允许比较 acc 的大小）：
  0. texts       判官看到的**文本**相同（同一个 base label 不等于同一批文本：P167 的对照臂是插删版）
  1. judge       判官模型相同（records 里的 model 字段 / 台账）
  2. author      参照作者相同（静态表；不同作者绝不可比）
  3. base        对照臂的基座文本相同（同一份 ctrl 文本；P153–P155 与 P158–P163 不同源）
  4. items       每族篇数相同（P165/P166 是 5 篇/族，其余 20 篇/族）
  5. wins        窗集合相同
  6. orders      呈现顺序集合相同
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"

# 参照作者与基座：静态登记（改动必须同步 docs/trace.md）
META = {
    "P153": dict(author="何夕", base="lean6 篇0-19", texts="lean6(原)", judge="deepseek-flash"),
    "P154": dict(author="何夕", base="lean6 篇20-39", texts="lean6(原)", judge="deepseek-flash"),
    "P155": dict(author="王晋康", base="lean6 王晋康", texts="lean6(原)", judge="deepseek-flash"),
    "P158": dict(author="何夕", base="lean6", texts="lean6(原)", judge="deepseek-flash"),
    "P159": dict(author="何夕", base="simback", texts="simback(原)", judge="deepseek-flash"),
    "P161": dict(author="何夕", base="simback", texts="simback(原)", judge="deepseek-flash"),
    "P162": dict(author="何夕", base="simoff", texts="simoff(原)", judge="deepseek-flash"),
    "P163": dict(author="何夕", base="simlen", texts="simlen(原)", judge="deepseek-flash"),
    "P165": dict(author="何夕", base="simback", texts="simback(原)", judge="qwen-flash"),
    "P166": dict(author="何夕", base="simback", texts="simback(原)", judge="glm"),
    "P167": dict(author="何夕", base="simback",
                 texts="simback→插删版(k/k+1 标记保留)", judge="deepseek-flash"),
}
FILES = {
    "P153": "qq_p153_rank5.json", "P154": "qq_p154_items20.json", "P155": "qq_p155_xauthor.json",
    "P158": "qq_p158_abs.json", "P159": "qq_p159_abs.json", "P161": "qq_p161_abs.json",
    "P162": "qq_p162_abs.json", "P163": "qq_p163_abs.json",
    "P165": "qq_p165_pilot_qwenflash.json", "P166": "qq_p166_pilot_glm.json",
    "P167": "qq_p167_p480b.json",
}


def load(batch: str) -> dict:
    p = RES / FILES[batch]
    d = json.loads(p.read_text(encoding="utf-8"))
    rec = d["records"] if "records" in d else d
    items = Counter(r["pair"] for r in rec.values())
    return {
        "batch": batch,
        "n_records": len(rec),
        "items_per_pair": sorted(set(items.values())),
        "wins": tuple(sorted({r["win"] for r in rec.values()})),
        "orders": tuple(sorted({r["order"] for r in rec.values()})),
        "conds": tuple(sorted({r["cond"] for r in rec.values()})),
        "judge": META[batch]["judge"],
        "author": META[batch]["author"],
        "base": META[batch]["base"],
        "texts": META[batch]["texts"],
    }


def compare(a: str, b: str) -> bool:
    fa, fb = load(a), load(b)
    diffs = []
    for k in ("judge", "author", "base", "texts", "wins", "orders", "items_per_pair"):
        if fa[k] != fb[k]:
            diffs.append("%s: %s=%r vs %s=%r" % (k, a, fa[k], b, fb[k]))
    if diffs:
        print("❌ %s 与 %s 的 acc **不可相减**：" % (a, b))
        for d in diffs:
            print("   · " + d)
        print("   ⇒ 只能比较 Δ 的符号/方向；要比较绝对准确率须补跑同条件的臂。")
        return False
    print("✅ %s 与 %s 的可比性条件全部满足（判官/作者/基座/篇数/窗/顺序）" % (a, b))
    print("   ⇒ 比值、差值、对数比都可报；仍需注意跨批是不同文本对。")
    return True


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--all" in sys.argv or not args:
        print("%-5s %-6s %-7s %-9s %-11s %-9s %s"
              % ("批", "n", "判官", "作者", "基座", "篇/族", "窗"))
        for bt in FILES:
            if not (RES / FILES[bt]).exists():
                continue
            f = load(bt)
            print("%-5s %-6d %-7s %-9s %-11s %-9s %s"
                  % (f["batch"], f["n_records"], f["judge"], f["author"], f["base"],
                     "/".join(map(str, f["items_per_pair"])), f["wins"]))
        return 0
    if len(args) != 2:
        print("用法：python -X utf8 code/qq_acc_compare.py A B   |   --all")
        return 2
    return 0 if compare(args[0], args[1]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
