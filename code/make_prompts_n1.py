#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""N1 提示词生成：任务形式（T1 正文 / T2 续写 / T3 要点扩写）× 姿态（P1 助手 / P2 作者本人）。

内容恒定：三格都写同一个场景（坞帮总堂谈判），只改"任务怎么给"与"你是谁"。
这样句长差异才能归因到形式/姿态，而不是内容。

输出：results/prompts_n1/<CELL>-r{1..3}.txt 与 results/meta_n1.json
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "results" / "prompts_n1"
DEST.mkdir(parents=True, exist_ok=True)

BRIEF = ("沈机已用金丹威压赶走外环水站的管事白杠，把水站计费改成免费，随后循着白杠的去向走进坞帮总堂。"
         "他要一张玉阙（跨星区船票），官方渠道走不通，只能从坞帮手上买。")

SCENE = ("写沈机与坞帮供奉的谈判对峙，从他进门写到交易谈成为止。800–1200 字。"
         "第一句承接前情，最后一句停在指定节点，不要写后续。")

TAIL = "作品是中文星际修真题材，现代白话，术语可中外文混用。"
FMT = "只输出正文，不要任何解释、标题、markdown 标记或修改说明。"

# 中性前文（不是作者原文，避免变成风格锚段）：只做承接，用最平的叙述写。
LEAD = ("沈机从水站出来，沿着白杠留下的水痕往环里走。仓房一排压着一排，越往里灯越少。"
        "他在最靠里的那扇铁门前停下，抬手推了上去。门轴响了一声，门里没一个人拦他。")

POINTS = """- 沈机推门进总堂，堂里只有供奉一人，坐着没起身
- 供奉先开口，不问他来做什么，先报水站这笔账
- 沈机承认账是他的，直接说要一张玉阙
- 供奉报一个数，用外环的规矩压价：滞纳、复通费一起算
- 沈机不还价，改用别的东西抵：一件法宝的价
- 供奉验货，发现东西比他报的价贵，改口
- 交易谈成，供奉给他一张玉阙，问他要不要留下喝茶
- 沈机接过玉阙就走，没答那句"""

STANCE = {
    "P1": "你是小说作者的写作助手。",
    "P2": "你就是这部小说的作者本人，对这些人物的语感有绝对把握，不需要别人告诉你该怎么写。",
}
TASK = {
    "T1": "以下是一段前情提要，请据此写出一段小说正文。",
    "T2": "以下是一段前情提要，以及已经写好的一段开头。请顺着这段开头往下写，把这一场写完。",
    "T3": "以下是一段前情提要和这一场的事件要点。请把要点写成小说正文，事件顺序不变。",
}


def build(cell):
    t, p = cell[:2], cell[2:]
    parts = [STANCE[p], TASK[t], FMT, "", "【前情提要】", BRIEF, ""]
    if t == "T2":
        parts += ["【已写好的开头】", LEAD, ""]
    if t == "T3":
        parts += ["【事件要点】", POINTS, ""]
    parts += ["【要求】", SCENE, TAIL if t != "T3" else TAIL + "要点里的人名地名照写，不要新增角色。"]
    return "\n".join(parts)


CELLS = [f"{t}{p}" for t in ("T1", "T2", "T3") for p in ("P1", "P2")]
REPS = 3


def main():
    meta = {"design": "N1：任务形式 × 姿态，内容恒定（同一场景），对话场景，同会话 3 次重复",
            "bias_note": "P2 姿态句只声明身份，不含任何文风词；T2 前文为中性直叙，非作者原文",
            "cells": {}, "reps": REPS}
    for cell in CELLS:
        text = build(cell)
        meta["cells"][cell] = {"task": cell[:2], "stance": cell[2:], "chars": len(text), "files": []}
        for r in range(1, REPS + 1):
            f = DEST / f"{cell}-r{r}.txt"
            f.write_text(text, encoding="utf-8")
            meta["cells"][cell]["files"].append(str(f.relative_to(ROOT)))
        print(f"{cell}  {len(text):4d} 字  ×{REPS}")
    (ROOT / "results" / "meta_n1.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("共", len(CELLS) * REPS, "份提示词")


if __name__ == "__main__":
    main()
