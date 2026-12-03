# -*- coding: utf-8 -*-
"""R102 装置：在 N4 装置（prompts_r25）上叠加人评给的三条硬规则。

为什么这样拼：R101 的起点是 N10/N4 这条线（`plans/31` §37），人评挑出来的四类缺陷
里有三类是 N4 装置**没有明文禁止**的（顶针只禁了「名词末→下句开头」，助词省略与喻体域完全没管）。
所以 R102 = N4 原封不动 + 三条补充，装置层面只动这三处，别的都不动，
这样「R102 的结果」才能归因到这三条上而不是归因到别的改动。

用法：python -X utf8 code/make_prompts_r102.py
输出：results/prompts_r102/s1n13.txt、s2n13.txt（含 sha16 便于引用）
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SRC = ROOT / "results" / "prompts_r25"
DST = ROOT / "results" / "prompts_r102"

# 三条补充：每条都对着一条人评原话写，不写指标、不给数值
ADD = """

【新增三条（人评指出的毛病，必须守）】

一、相邻的两个分句、相邻的两句，不许共用同一个实词。
名词、动词、形容词都算实词；代词（他、它、这、那）和人名不算。
上一句末尾那个词，绝不许出现在下一句的任何位置——不是「不许出现在开头」，是任何位置。
要接就换说法、换主语，或者干脆把两句并成一句。
   错例：他坐了一整夜，坐得眼睛发涩。
   错例：眼睛盯住那支浮子，浮子往下掉一毫米。
   对例：他守了一整夜，眼睛发涩也不挪。
   对例：目光落在那支浮子上，往下掉一毫米就要起身。

二、动词后头该有的「着」不许省。
凡是「东西留在某处」的动词——挂、贴、隔、罩、装、塞、嵌、铺、拴、绑、围、架、压、垫、插、摆、摊、蒙、悬、搁——
后面接数量词的时候，必须写成「动词 + 着 + 数量词」，或者改成「动词 + 了」的完成说法。
   错例：加氯间的墙面挂一张表。
   对例：加氯间的墙面挂着一张表。／加氯间的墙面挂了一张表。

三、比喻的喻体只许用日常、自然、身体这三类东西。
可以拿纸、布、桌椅、门窗、碗、绳、雨、风、土、石头、手、骨头、嗓子这些东西打比方；
不许拿机器零件、仪表、读数、数学概念当喻体（绳子绷紧、齿轮咬合、概率收敛这类一律不许）。
宁可少打比方，一段里有一处就够。
"""


def main() -> int:
    DST.mkdir(parents=True, exist_ok=True)
    for n in (1, 2):
        src = SRC / ("s%dn4.txt" % n)
        base = src.read_text(encoding="utf-8")
        text = base.rstrip() + ADD
        dst = DST / ("s%dn13.txt" % n)
        dst.write_text(text, encoding="utf-8")
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        print("s%dn13.txt  %d 字  sha16=%s  （源 %s + 三条）" % (n, len(text), sha, src.name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
