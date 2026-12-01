# -*- coding: utf-8 -*-
"""生成 R1 三臂提示词（A 基础 / B 对白 / C 标点安慰剂）。

设计依据见 `docs/gen_prompt_v4.md`。本脚本只写提示词与 _meta.json，**不生成样本**，
样本由子代理按各自提示词一次成稿写入 `results/samples_r1/<stem>.md`。

用法：python code/make_r1_batch.py
产出：results/prompts_r1/{a1..a6,b1..b6,c1..c6}.txt + _meta.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BATCH = sys.argv[1] if len(sys.argv) > 1 else "r1b"
OUT = ROOT / "results" / f"prompts_{BATCH}"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SCENE = """一座环日轨道上的中继站，两名值守人员。其中一名刚发现站上的姿态数据对不上，
两个人就这件事说了几句，然后其中一个人去舱外看一个部件。
时间是这段值守的第三个月。不出现地球上的场景。"""

BASE = f"""写一段约 1200 字的中文科幻小说片段。一次成稿，不要先写草稿再改。

场景：{SCENE}

【分句交界处怎么开头】
十个分句交界的地方：两个左右用代词起头（他、它、这、那、其），
一个左右用连词起头（但、于是、所以、不过、而），剩下六七个用名词、动词、
数量或者别的方式起头。虚词不要密集出现，通篇看下来虚词占的比例要低。

上一个分句末尾落在的那个名词，不要拿它当下一个分句的开头。
上一个分句末尾的那个字或词，不许出现在下一个分句的开头四个字里；
先垫一个「而」「但」「于是」，或者用「那」「这」加它接上去，也算犯，一样不许。

【句子长短要拉开】
整段写二十五到三十句。其中四句是短句，每句不超过九个字，单独成句。
另外五句是长句，每句四十字以上，中间可以带两三个分句。
剩下的句子长短随意，但不要连着三句的长短都差不多。

【定语】
全段八到十处，是一个名词前面连着出现两个「的」，两个「的」之间夹三到八个字，
中间不断开、不加标点。比方说「他从舱里带出来的那本旧册子」。

【数字】只在其中一处地方出现，那里给两三个确切的读数或尺寸，其余部分完全不给量值。

【段落】全段分九到十一个自然段，一个自然段里放两三句，不要一句一段。
段与段之间空一行，段首不缩进。

【句式】不要写「不是……，是……」这种先否定再纠正的句式。
"""

DLG = """
【对白】
这一段里有两个人对着说话，用双引号。全段十个左右自然段，其中两段是对白段：
一段以引号开头、整段不超过四十字；另一段引语前后带着「说」「问」「答」这类动词。
其余自然段照常写动作和景物。不要把对白拆成一句一段，也不要让两个人说的话一个腔调。
"""

PUNCT = """
【标点】
句末一律用句号，全段不用感叹号；省略号只用一处。破折号最多两处，
不要用它来转换话题。不用分隔线、不用小标题、不用括号补充说明。
每一句都要有句末标点，不许逗号一逗到底。数字和单位写在一起，中间不空格。
全段只用一种引号，不要混用。句号不要连用。
"""

ARMS = {"A": BASE, "B": BASE + DLG, "C": BASE + PUNCT}
N_PER_ARM = 6


def main() -> int:
    if not (len(DLG) == len(PUNCT) or abs(len(DLG) - len(PUNCT)) <= 10):
        print(f"!! 安慰剂块与对白块长度差 {len(DLG) - len(PUNCT)} 字 >10，配平失败", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {}
    for arm, text in ARMS.items():
        for i in range(1, N_PER_ARM + 1):
            stem = f"{arm.lower()}{i}"
            (OUT / f"{stem}.txt").write_text(text, encoding="utf-8")
            meta[stem] = {"arm": arm, "scene": "s1", "rep": i}
    (OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    print(f"三臂 × {N_PER_ARM} = {len(meta)} 份提示词 → {OUT}")
    for arm, text in ARMS.items():
        print(f"  {arm} 臂 提示词 {len(text)} 字")
    print(f"  B−C 长度差 {len(DLG) - len(PUNCT):+d} 字（配平要求 |差|≤10）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
