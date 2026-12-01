#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""N2 提示词：a 基线 / b 定量目标 / c 体裁内示范（来自 7 本网文，非作者原文）。

b 的目标值取**作者自身值**（均句长 26.81、≤12 字句 27.70%、>35 字句 26.51%），
这样"个人目标"与 c 的"体裁示范"是两条不同路线，能回答 G2 里的二选一。
c 的示范段从网文里按"句长落在 22–30、引号不过密"筛出，只当结构示范，不当文风锚段。

输出 results/prompts_n2/<ARM>-<SCENE>-r{1..3}.txt、results/n2_snippets.json、results/meta_n2.json
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import metrics, n_chars, paragraphs  # noqa: E402

DEST = ROOT / "results" / "prompts_n2"
DEST.mkdir(parents=True, exist_ok=True)

FMT = "只输出正文，不要任何解释、标题、markdown 标记或修改说明。"
TAIL = "作品是中文星际修真题材，现代白话，术语可中外文混用。"

SCENES = {
    "dialogue": {
        "brief": ("沈机已用金丹威压赶走外环水站的管事白杠，把水站计费改成免费，随后循着白杠的去向走进坞帮总堂。"
                  "他要一张玉阙（跨星区船票），官方渠道走不通，只能从坞帮手上买。"),
        "req": ("写沈机与坞帮供奉的谈判对峙，从他进门写到交易谈成为止。800–1200 字。"
                "第一句承接前情，最后一句停在指定节点，不要写后续。"),
    },
    "combat": {
        "brief": ("外环水站，郑烽不懂修真界的规矩，拔剑对人，被红花一伙下了重手。"
                  "沈机本打算袖手旁观，但意识里的第一协议在这一刻强制触发。"),
        "req": ("写沈机出手救下郑烽这一段，从他动到对方被压制为止。800–1200 字。"
                "第一句承接前情，最后一句停在指定节点，不要写后续。"),
    },
}

# b 臂：作者自身的六轴值，只取与句长相关的三条（其余三条不好用自然语言约束，且已有反例）
TARGETS = ("均句长（每句平均字数）在 26 字左右；12 字以内的短句不超过 30%；"
           "35 字以上的长句不少于 20%。")

SNIP_CHARS = (240, 620)

# 网文 txt 里混着作者的话（书评区闲谈、求票、感谢打赏、更新说明）。这些段落句长分布很"标准"，
# 但不是叙事，拿来当结构示范会教错东西。第一版就挑中了《完美世界》一段书评闲谈，这里必须挡掉。
JUNK = ("书评", "订阅", "推荐票", "月票", "求票", "打赏", "读者", "本章", "更新", "作者的话",
        "收藏", "QQ群", "公众号", "感谢", "首发", "转载", "盗版", "字数", "请假", "加更",
        "上一章", "下一章", "目录", "全文阅读", "手机版", "笔趣阁")


def _clean_para(p):
    return not any(j in p for j in JUNK)


def pick_snippets(scene):
    """按场景挑 3 段：2 连续段落、240–620 字、句长落带、且句法像该场景（对话/动作）。"""
    src = sorted((ROOT / "data" / "corpora" / "webnovels").glob("*.txt"))
    picked, seen_files = [], set()
    for f in src:
        if f.stem in seen_files:
            continue
        text = f.read_text(encoding="utf-8", errors="ignore")
        ps = [p.strip() for p in paragraphs(text) if p.strip()]
        lo = int(len(ps) * 0.05)          # 跳过开头（书名/简介/序）
        for i in range(lo, len(ps) - 2):
            run = ps[i:i + 2]
            if not all(_clean_para(p) for p in run):
                continue
            s = "\n".join(run)
            c = n_chars(s)
            if not (SNIP_CHARS[0] <= c <= SNIP_CHARS[1]):
                continue
            m = metrics(s)
            if not (22.0 <= m["mean_sent_len"] <= 30.0 and m["dash_per1k"] <= 6):
                continue
            if scene == "dialogue" and m["quote_any_per1k"] < 6:
                continue
            if scene == "combat" and (m["quote_any_per1k"] > 8 or m["action_per1k"] < 8):
                continue
            picked.append({"scene": scene, "file": f.name, "start_para": i, "chars": c,
                           "mean_sent_len": round(m["mean_sent_len"], 2),
                           "quote_any_per1k": round(m["quote_any_per1k"], 2),
                           "action_per1k": round(m["action_per1k"], 2),
                           "text": s})
            seen_files.add(f.stem)
            break
        if len(picked) >= 3:
            break
    return picked


def build(arm, scene, snippets):
    parts = ["你是小说作者的写作助手。以下是一段前情提要，请据此写出一段小说正文。", FMT, "",
             "【前情提要】", SCENES[scene]["brief"], "", "【要求】", SCENES[scene]["req"], TAIL]
    if arm == "b":
        parts += ["", "【句长目标】", TARGETS,
                  "写作时对照这三条自己数一遍，宁可句子长一点，不要碎。"]
    if arm == "c":
        parts += ["", "【结构示范】",
                  "以下是三段同题材热门小说的段落。只学它们的句子长短与标点习惯，内容不要照搬。"]
        for k, s in enumerate(snippets, 1):
            parts += ["", f"（{k}）", s["text"]]
    return "\n".join(parts)


ARMS = ("a", "b", "c")
REPS = 3


def main():
    snips = {sc: pick_snippets(sc) for sc in SCENES}
    for sc, ss in snips.items():
        print(f"{sc} 示范段：", [(s["file"], s["chars"], s["mean_sent_len"],
                                s["quote_any_per1k"], s["action_per1k"]) for s in ss])
    (ROOT / "results" / "n2_snippets.json").write_text(
        json.dumps({"note": "c 臂结构示范段（来自 7 本网文，非作者原文；已挡掉书评/求票/更新说明段落）",
                    "snippets": [s for ss in snips.values() for s in ss]},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    meta = {"design": "N2：a 基线 / b 定量目标（作者自身值）/ c 体裁内示范；2 场景 × 3 次 = 18",
            "targets": TARGETS, "arms": {}, "reps": REPS}
    for arm in ARMS:
        for scene in SCENES:
            body = build(arm, scene, snips[scene])
            key = f"{arm}-{scene}"
            meta["arms"][key] = {"chars": len(body), "files": []}
            for r in range(1, REPS + 1):
                f = DEST / f"{key}-r{r}.txt"
                f.write_text(body, encoding="utf-8")
                meta["arms"][key]["files"].append(str(f.relative_to(ROOT)))
            print(f"{key:18s} {len(body):4d} 字 ×{REPS}")
    (ROOT / "results" / "meta_n2.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
