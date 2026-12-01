#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R6b / R7 提示词。

R6b：战斗场景独立重测（a' 基线 / b' 数值目标），用于判定 R6 里贴线的 H-R6d 是否复现。
     提示词与 R6 完全一致，只是样本是新的。

R7 ：分场景目标。对话用作者"对白密集段"的实测值，战斗用作者"动作密集段"的实测值，
     并额外要求长短交错（防止 R6 的战斗场景把句长方差压平）。
     作者实测（results/baseline.json）：
       对话密集 n=7：均句长 22.35、cv 0.811、≤12 字 38.11%、>35 字 20.37%
       动作密集 n=9：均句长 26.26、cv 0.780、≤12 字 31.03%、>35 字 25.54%
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"
BASE = json.loads((R / "baseline.json").read_text(encoding="utf-8"))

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

B_TARGETS = ("均句长（每句平均字数）在 26 字左右；12 字以内的短句不超过 30%；"
             "35 字以上的长句不少于 20%。")
B_TAIL = "写作时对照这三条自己数一遍，宁可句子长一点，不要碎。"


def f_targets(scene):
    dd, ad = BASE["dialogue_dense"]["mu"], BASE["action_dense"]["mu"]
    src = dd if scene == "dialogue" else ad
    t = (f"均句长（每句平均字数）在 {src['mean_sent_len']:.0f} 字左右；"
         f"12 字以内的短句占 {src['share_le12']:.0f}% 上下；"
         f"35 字以上的长句占 {src['share_gt35']:.0f}% 上下。")
    extra = ("长短句要一路交替，别写成整段都是长句——短句和长句的比例就按上面的数来。"
             if scene == "combat" else
             "对白之间要夹叙述，别一句对白一个自然段。")
    return t, extra


def build_r6b(arm, scene):
    parts = ["你是小说作者的写作助手。以下是一段前情提要，请据此写出一段小说正文。", FMT, "",
             "【前情提要】", SCENES[scene]["brief"], "", "【要求】", SCENES[scene]["req"], LEN, TAIL]
    if arm == "b":
        parts += ["", "【句长目标】", B_TARGETS, B_TAIL]
    return "\n".join(parts)


def build_r7(arm, scene):
    tgt, extra = f_targets(scene)
    parts = ["你是小说作者的写作助手。以下是一段前情提要，请据此写出一段小说正文。", FMT, "",
             "【前情提要】", SCENES[scene]["brief"], "", "【要求】", SCENES[scene]["req"], LEN, TAIL,
             "", "【句长目标】", tgt, extra]
    return "\n".join(parts)


def dump(batch, pairs, meta):
    dest = R / f"prompts_{batch}"
    dest.mkdir(parents=True, exist_ok=True)
    for name, body in pairs:
        (dest / f"{name}.txt").write_text(body, encoding="utf-8")
    (R / f"meta_{batch}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(batch, "->", len(pairs), "份")


def main():
    r6b = [(f"{arm}-combat-r{r}", build_r6b(arm, "combat"))
           for arm in ("a", "b") for r in range(1, 7)]
    dump("r6b", r6b, {"design": "R6b：战斗场景独立重测 a' vs b'，各 6 次（12 份）",
                      "why": "R6 的 H-R6d（战斗 ≤12 句）p1 0.0043 贴线且被样本版本翻转，需独立样本判定",
                      "note": "提示词与 R6 逐字一致，仅样本为新的", "length_constraint": LEN})
    r7 = [(f"f-{sc}-r{r}", build_r7("f", sc)) for sc in SCENES for r in range(1, 7)]
    dump("r7", r7, {"design": "R7：分场景数值目标（f 臂），对话 6 次 + 战斗 6 次（12 份）",
                    "targets": {sc: f_targets(sc)[0] for sc in SCENES},
                    "extra": {sc: f_targets(sc)[1] for sc in SCENES},
                    "control": "复用 R6 的 a' 两格（同一提示词），非同期随机化——对比时须注明",
                    "author_values": {"dialogue_dense": {k: round(v, 3) for k, v in BASE["dialogue_dense"]["mu"].items() if k in ("mean_sent_len", "sent_len_cv", "share_le12", "share_gt35")},
                                      "action_dense": {k: round(v, 3) for k, v in BASE["action_dense"]["mu"].items() if k in ("mean_sent_len", "sent_len_cv", "share_le12", "share_gt35")}}})
    for n, b in r7[:2]:
        print(n, len(b), "字")


if __name__ == "__main__":
    main()
