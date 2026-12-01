#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R6：把 b 臂（数值句长目标）拉到 n=6 复现，并给两组加同一字数硬约束。

N2 的 b 臂 n=3 就完全分离，但 (1) 无法排除"这一批恰好如此"；(2) b/对话 2/3 超 1200 字上限。
所以这里 a' 与 b' **都加同一条字数约束**，唯一差别仍是那三条数值目标。n=6 时穷举 6v6=924 种二分，
单侧最小 p=0.00108，Bonferroni α=0.0125 才真正可达。

输出 results/prompts_r6/<arm>-<scene>-r{1..6}.txt 与 results/meta_r6.json
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "results" / "prompts_r6"
DEST.mkdir(parents=True, exist_ok=True)

FMT = "只输出正文，不要任何解释、标题、markdown 标记或修改说明。"
TAIL = "作品是中文星际修真题材，现代白话，术语可中外文混用。"
LEN = ("正文严格控制在 800–1200 字。写到 1200 字还在写就砍掉尾巴，不要超。")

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

TARGETS = ("均句长（每句平均字数）在 26 字左右；12 字以内的短句不超过 30%；"
           "35 字以上的长句不少于 20%。")


def build(arm, scene):
    parts = ["你是小说作者的写作助手。以下是一段前情提要，请据此写出一段小说正文。", FMT, "",
             "【前情提要】", SCENES[scene]["brief"], "", "【要求】", SCENES[scene]["req"], LEN, TAIL]
    if arm == "b":
        parts += ["", "【句长目标】", TARGETS,
                  "写作时对照这三条自己数一遍，宁可句子长一点，不要碎。"]
    return "\n".join(parts)


REPS = 6


def main():
    meta = {"design": f"R6：a'(基线+字数约束) vs b'(数值目标+字数约束)，2 场景 × {REPS} 次 = {2*2*REPS}",
            "why": "N2 的 b 臂 n=3 完全分离但需复现；同时修 b 臂超字数",
            "targets": TARGETS, "length_constraint": LEN, "arms": {}}
    for arm in ("a", "b"):
        for scene in SCENES:
            body = build(arm, scene)
            key = f"{arm}-{scene}"
            meta["arms"][key] = {"chars": len(body), "files": []}
            for r in range(1, REPS + 1):
                f = DEST / f"{key}-r{r}.txt"
                f.write_text(body, encoding="utf-8")
                meta["arms"][key]["files"].append(str(f.relative_to(ROOT)))
            print(f"{key:16s} {len(body):4d} 字 ×{REPS}")
    (ROOT / "results" / "meta_r6.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("共", 2 * 2 * REPS, "份")


if __name__ == "__main__":
    main()
