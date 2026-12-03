# -*- coding: utf-8 -*-
"""生成 R152 的人工去顶针版（逐处最小替换，每处替换都写进 EDITS 供文档引用）。

为什么由我手工而不是模型：R151 的机械删除造病句、R152 的模型改写对 s1 原样返回、
对 s2 只改 3 处还改出「流量计，浮子」。逐处最小替换是唯一可控的方式；
代价是我成为改写者——用「同时做中性改写对照」来抵消「任何编辑都会降质」的假效应。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from aux_defects import detect  # noqa: E402

OUT = ROOT / "results" / "samples_r152"

# (原句片段, 改后片段, 说明) —— 顺序无关，全部做全串替换
EDITS = {
    "s1": [
        ("复诵完了监护人才点头，点头以后才能进行下一项",
         "复诵完了监护人才点头，点过头才能进行下一项", "点头→点过头，破 2 字衔接"),
        ("油温超过七十五度要开风扇，风扇一开，屋子里的灰全被吹起来",
         "油温超过七十五度要开风扇，一开风扇，屋子里的灰全被吹起来", "调序，去掉「风扇一开」重复"),
        ("记完再对一遍平衡度，平衡度超出百分之十就要查线路",
         "记完再对一遍平衡度，一旦超出百分之十就要查线路", "平衡度→一旦，破 3 字衔接"),
        ("肩头压出一道红印，红印过两天才消",
         "肩头压出一道红印，过两天才消", "删重复主语「红印」"),
        ("改完没有记录，记录本上还是原来的画法",
         "改完没有记录，本子上还是原来的画法", "记录本→本子，破 2 字衔接"),
    ],
    "s2": [
        ("孔口装一块厚玻璃，玻璃外面又罩一层铁丝网",
         "孔口装一块厚玻璃，外侧又罩一层铁丝网", "玻璃→外侧"),
        ("反了要倒吸，倒吸一回这瓶就废",
         "反了要倒吸，真倒吸一回这瓶就废", "倒吸→真倒吸，破衔接"),
        ("箱面有一支转子流量计，流量计的浮子停在小红线上才算对",
         "箱面有一支转子流量计，里面那根浮子停在小红线上才算对", "流量计的→里面那根"),
        ("滴进两滴试剂再摇匀，摇匀之后再比色",
         "滴进两滴试剂再摇匀，摇过了再比色", "摇匀→摇过了"),
        ("发红是加多了，加多了的水喝起来像含着一口铁锈",
         "发红是加多了，这种水喝起来像含着一口铁锈", "加多了的水→这种水"),
        ("像含着一口铁锈，铁锈味在舌根留得很久",
         "像含着铁锈，那味儿在舌根留得很久", "铁锈味→那味儿，破 2 字衔接"),
        ("连值了三个夜班，夜班时小袁将椅子搬到流量计跟前坐",
         "连值三个夜班，夜里小袁将椅子搬到流量计跟前坐", "夜班时→夜里"),
        ("眼睛盯住那支浮子，浮子往下掉一毫米就起身去拧阀门",
         "眼睛盯住那支浮子，只要往下掉一毫米就起身去拧阀门", "浮子往下掉→一往下掉"),
        ("画了一条折线，折线的两头都标了日子",
         "画了一条折线，两头都标了日子", "删重复「折线的」"),
    ],
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for tag, edits in EDITS.items():
        raw = (ROOT / "results/samples_r97" / f"{tag}n12.md").read_text(encoding="utf-8")
        t = raw
        missed = []
        for old, new, _why in edits:
            if old not in t:
                missed.append(old[:22])
                continue
            t = t.replace(old, new, 1)
        ref, got = detect(raw), detect(t)
        print(f"\n[{tag}] 字 {ref['hanzi']}→{got['hanzi']}（Δ{got['hanzi'] - ref['hanzi']:+d}）"
              f" Dc {ref['n']['Dc']}→{got['n']['Dc']} A {ref['n']['A']}→{got['n']['A']}")
        if missed:
            print("  ⚠ 未命中的替换：" + "；".join(missed))
        else:
            print("  ✅ 全部替换命中")
        if got["n"]["Dc"]:
            print("  ⚠ 残留顶针：" + "；".join(got["hit"]["Dc"]))
        (OUT / f"{tag}_dzhand.md").write_text(t, encoding="utf-8")
    print("\n→ results/samples_r152/{s1,s2}_dzhand.md")


if __name__ == "__main__":
    main()
