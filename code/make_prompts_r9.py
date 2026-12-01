#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R9（第二轮）：g 臂独立复现 + i 臂自检（18 份）。

第一轮 R8 给出第一个两场景全轴在带的配方（g），但对照是复用 R6 的 a'、n=6，
而且"幅度不稳"的前科很重（同提示词两批差 5.9 字）。所以第二轮第一件事是**独立复现 g**：
新样本、同一提示词，看两场景带外轴是否还是 0、落点是否还在作者值附近。

同时加一个 i 臂：在 g 的对话目标后面追加"写完自己数一遍、不达标就改一遍再交"。
它测的是"让模型自查能否补上那 5–7 字的欠冲"，代价只是几行提示词。

  g-对话（复现）6 次 / g-战斗（复现）6 次 / i-对话（自检）6 次
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"

FMT = "只输出正文，不要任何解释、标题、markdown 标记或修改说明。"
TAIL = "作品是中文星际修真题材，现代白话，术语可中外文混用。"
LEN = "正文严格控制在 800–1200 字。写到 1200 字还在写就砍掉尾巴，不要超。"

SCENES = {
    "dialogue": {
        "brief": ("沈机已用金丹威压赶走外环水站的管事白杠，把水站计费改成免费，随后循着白杠的去向走进坞帮总堂。"
                  "他要一张玉阙（跨星区船票），官方渠道走不通，只能从坞帮手上买。"),
        "req": ("写沈机与坞帮供奉的谈判对峙，从他进门写到交易谈成为止。"
                "第一句承接前情，最后一句停在指定节点，不要写后续。"),
    },
    "combat": {
        "brief": ("外环水站，郑烽不懂修真界的规矩，拔剑对人，被红花一伙下了重手。"
                  "沈机本打算袖手旁观，但意识里的第一协议在这一刻强制触发。"),
        "req": ("写沈机出手救下郑烽这一段，从他动到对方被压制为止。"
                "第一句承接前情，最后一句停在指定节点，不要写后续。"),
    },
}

G = {
    "dialogue": ("均句长（每句平均字数）在 32 字左右；12 字以内的短句占 25% 上下；35 字以上的长句占 30% 上下。"
                 "对白之间要夹叙述，别一句对白一个自然段。",
                 "写的时候按这三条数一遍，句子该长就长，不要怕长。"),
    "combat": ("均句长（每句平均字数）在 30 字左右；12 字以内的短句不少于 30%；"
               "长短句必须明显交替——要有一批很短的句子，也要有一批很长的句子，不要写成整段都是同一档长度。",
               "不要为了把句子写长就把短句全删掉；短句在这种段落里是节奏，不是冗余。"),
}

SELFCHECK = ("交稿前自己数一遍：把每句的字数排出来，看均句长够不够 32 字、12 字以内的短句是不是在 25% 上下、"
             "35 字以上的长句有没有三成。不达标就先改成达标，再交最终稿；最终只输出改好的正文，不要写你改了什么。")


def build(arm, scene):
    tgt, extra = G[scene]
    parts = ["你是小说作者的写作助手。以下是一段前情提要，请据此写出一段小说正文。", FMT, "",
             "【前情提要】", SCENES[scene]["brief"], "", "【要求】", SCENES[scene]["req"], LEN, TAIL,
             "", "【句长目标】", tgt, extra]
    if arm == "i":
        parts += ["", "【交稿前自检】", SELFCHECK]
    return "\n".join(parts)


def main():
    pairs = [(f"g-{sc}-r{r}", build("g", sc)) for sc in SCENES for r in range(1, 7)]
    pairs += [(f"i-dialogue-r{r}", build("i", "dialogue")) for r in range(1, 7)]
    d = R / "prompts_r9"
    d.mkdir(parents=True, exist_ok=True)
    for n, b in pairs:
        (d / f"{n}.txt").write_text(b, encoding="utf-8")
    (R / "meta_r9.json").write_text(json.dumps({
        "design": "R9：g 臂独立复现（对话 6 + 战斗 6）+ i 臂自检（对话 6）",
        "n": len(pairs), "length_constraint": LEN,
        "control": "R8 的 g 两格（同提示词，n=6）作为落点对照；R6 的 a' 作为基线对照",
        "rationale": "R8 给出第一个全轴在带的配方，但对照复用、n=6、且历史上幅度不稳 → 先独立复现再谈结论。",
        "prereg": {"H-R9a": "复现：g/对话 带外轴数 = 0（与 R8 一致）",
                   "H-R9b": "复现：g/战斗 带外轴数 = 0",
                   "H-R9c": "i 臂对话均句长 > g 臂对话均句长（右尾）——自检能否补上欠冲"},
        "alpha": "0.05/3=0.0167"},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("r9 ->", len(pairs))


if __name__ == "__main__":
    main()
