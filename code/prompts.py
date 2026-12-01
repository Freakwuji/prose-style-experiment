#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成 24 份实验提示词（4 臂 × 2 场景 × 3 重复），并落盘 meta.json。

设计约束：除【文风】段外，四臂提示词逐字相同；提示词全文随样本一同存档。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANCHORS = json.loads((ROOT / "results" / "anchors.json").read_text(encoding="utf-8"))

ARMS = ["A", "B", "C", "D"]
REPS = [1, 2, 3]

SCENES = {
    "dialogue": {
        "code": "S1",
        "title": "场景1·对话（谈判对峙）",
        "brief": (
            "沈机已用金丹威压赶走外环水站的管事白杠，把水站计费改成免费，"
            "随后循着白杠的去向走进坞帮总堂。他要一张玉阙（跨星区船票），"
            "官方渠道走不通，只能从坞帮手上买。"
        ),
        "task": "写沈机与坞帮供奉的谈判对峙，从他进门写到交易谈成为止。",
    },
    "combat": {
        "code": "S2",
        "title": "场景2·战斗（出手救人）",
        "brief": (
            "外环水站，郑烽不懂修真界的规矩，拔剑对人，被红花一伙下了重手。"
            "沈机本打算袖手旁观，但意识里的第一协议在这一刻强制触发。"
        ),
        "task": "写沈机出手救下郑烽这一段，从他动到对方被压制为止。",
    },
}

STYLE_B = "冷硬克制。短句为主。节奏快，少形容。对白口语化，不解释动机。避免华丽修辞与排比。"

CONTRACT = """在以上原文的基础上，遵守：
1. 句子长短要拉开：最长一句可到 60 字，最短可到 3 字。
2. 一段只做一件事。
3. 每条信息只汇报一次，不要用第二句解释第一句。
4. 允许留白：读者算得出来的，不写。
5. 禁止「不是 A，是 B」的句式。
6. 禁止在破折号后追加解释；破折号每千字不超过 3 处。
7. 禁止用一句话单独成段来制造停顿，每千字不超过 2 次。
8. 禁止以「他没有说话」这类总结句收尾。"""


def style_block(arm: str, scene: str) -> str:
    if arm == "A":
        return ""
    if arm == "B":
        return STYLE_B
    anchors = ANCHORS[scene]["anchors_text"]
    if arm == "C":
        return "按以下原文的语言组织方式写。只学它的句子长短、标点习惯、叙述距离，内容不要照搬。\n\n" + anchors
    return (
        "按以下原文的语言组织方式写。只学它的句子长短、标点习惯、叙述距离，内容不要照搬。\n\n"
        + anchors
        + "\n\n"
        + CONTRACT
    )


def build(arm: str, scene: str) -> str:
    s = SCENES[scene]
    parts = [
        "你是小说作者的写作助手。以下是一段前情提要，请据此写出一段小说正文。",
        "只输出正文，不要任何解释、标题、markdown 标记或修改说明。",
        "",
        "【前情提要】",
        s["brief"],
        "",
        "【要求】",
        s["task"] + "800–1200 字。第一句承接前情，最后一句停在指定节点，不要写后续。",
        "作品是中文星际修真题材，现代白话，术语可中外文混用。",
    ]
    sb = style_block(arm, scene)
    if sb:
        parts += ["", "【文风】", sb]
    return "\n".join(parts)


def main():
    prompts_dir = ROOT / "results" / "prompts"
    prompts_dir.mkdir(parents=True, exist_ok=True)
    (ROOT / "results" / "samples").mkdir(parents=True, exist_ok=True)
    meta = {"created": "2026-11-27", "arms": ARMS, "reps": REPS, "items": [],
            "anchors_source": "results/anchors.json",
            "note": "四臂提示词除【文风】段外逐字相同；未注入目标章开头片段（避免与文风臂混淆，属已知限制）。"}
    for scene in SCENES:
        for arm in ARMS:
            for rep in REPS:
                sid = f"{SCENES[scene]['code']}-{arm}{rep}"
                txt = build(arm, scene)
                (prompts_dir / f"{sid}.txt").write_text(txt, encoding="utf-8")
                meta["items"].append({
                    "id": sid, "scene": scene, "arm": arm, "rep": rep,
                    "prompt_file": f"results/prompts/{sid}.txt",
                    "prompt_chars": len(txt),
                    "sample_file": f"results/samples/{sid}.md",
                })
    (ROOT / "results" / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"生成 {len(meta['items'])} 份提示词 → {prompts_dir}")
    for it in meta["items"][:6]:
        print(f"  {it['id']}  {it['prompt_chars']} chars")


if __name__ == "__main__":
    main()
