# -*- coding: utf-8 -*-
"""R2 句长 CV 三臂提示词（预注册见 plans/13 §R2）。

**为什么换场景**：R1 的 B2 臂句长 CV 已到 0.635，那是「对白天然带短句」的副产品。
在带对白的场景上测方差块，会把别人的功劳记到自己账上。R2 用**单人无对白场景**。

**指令怎么来的（不拍脑袋）**：先量人类（`code/sentlen_profile.py` → `results/sentlen_profile.json`）：

| 语料 | 句/窗 | 均值 | SD | CV池化 | ≤6字 | ≥40字 | **≥60字** | P90 |
|---|---|---|---|---|---|---|---|---|
| 刘慈欣 Q0 参考 | 20 | 38.45 | 28.93 | 0.753 | 11.6% | 41.5% | **20.0%** | 76 |
| 刘慈欣 Q0 留出 | 20 | 37.96 | 25.63 | 0.675 | 7.6% | 41.8% | **17.6%** | 72 |
| 何夕 Q0 | 36 | 26.62 | 18.30 | 0.687 | 11.3% | 19.3% | 5.4% | 49 |
| 我的 288 份 Q0 | 38 | 30.81 | 15.45 | 0.501 | 2.5% | 24.6% | **4.1%** | 50 |
| R1 底座 18 份 | 33 | 35.24 | 20.25 | 0.574 | 13.5% | 52.9% | **7.2%** | 57 |

→ 缺口**不在均值、也不在「有没有长句」，而在长句的上限**：我的 ≥40 字已经 52.9%（比人类还多），
但 ≥60 字只有 7.2%（人类 17.6–20%），P90 停在 57（人类 72–76）。
**模型用句号把长句切碎了**——这是 CV 低的机械原因，所以新块专门打「句号只放句尾」。

用法：python code/make_r2_batch.py
产出：results/prompts_r2/{a,b,c}1..6.txt + _meta.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from make_r1_batch import BASE as BASE_R1, SCENE as SCENE_R1   # noqa: E402

OUT = ROOT / "results" / "prompts_r2"
N = 6

SCENE2 = """一座环日轨道上的中继站，只有一名值守人员。他一个人发现站上的姿态数据对不上，
一个人穿舱外服出去看那个部件。整段只有他一个人，没有第二个人在场，也没有人跟他说话。
时间是这段值守的第三个月。不出现地球上的场景。"""

BASE2 = BASE_R1.replace(SCENE_R1, SCENE2)

VAR_V2 = """
【句子长短要拉开·改】
上面【句子长短要拉开】那一条换成下面这一条，其余要求都不变。
整段写三十到三十六句。其中七句是短句，每句不超过六个字，单独成句；
九句是长句，每句六十字以上，其中至少三句到八十字以上；
剩下的句子十五到四十五字。
句号只放在真正的句尾：长句里该用逗号、分号、破折号的地方就用它们，
不许把一个长句拿句号切成两三句。长句和短句要挨着放，不要连着三句一样长。
"""

PLACEBO = """
【视角】
全段只用第三人称，只写他看得见、听得到、摸得到和做出来的东西。
不写他的内心独白，也不要用「他想」「他知道」「他明白」这一类引法，
他的判断只通过手上的动作和眼前的东西透出来。
事情按发生的先后顺序写，不要倒叙，也不要插叙别人的来历。
不要用括号补充说明，也不要用小标题或分隔线。
景物只写他当下一眼看得到的那一部分，不写全景，不写他没去过的远处。
"""

ARMS = {"A": BASE2, "B": BASE2 + VAR_V2, "C": BASE2 + PLACEBO}

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    d = len(VAR_V2) - len(PLACEBO)
    if abs(d) > 12:
        print(f"!! 强化块与安慰剂块长度差 {d} 字 >12，配平失败", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {}
    for arm, text in ARMS.items():
        for i in range(1, N + 1):
            stem = f"{arm.lower()}{i}"
            (OUT / f"{stem}.txt").write_text(text, encoding="utf-8")
            meta[stem] = {"arm": arm, "scene": "s2", "rep": i}
    (OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    print(f"三臂 × {N} = {len(meta)} 份提示词 → {OUT}")
    for arm, text in ARMS.items():
        print(f"  {arm} 臂 {len(text)} 字")
    print(f"  强化块 {len(VAR_V2)} / 安慰剂块 {len(PLACEBO)}，差 {d:+d} 字（要求 |差|≤12）")
    print(f"  场景为单人无对白（s2），底座 {len(BASE2)} 字")
    return 0


if __name__ == "__main__":
    sys.exit(main())
