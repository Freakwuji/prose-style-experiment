# -*- coding: utf-8 -*-
"""R13 · L 臂：按**人类实际落点**重写三条（R12 的 K 臂是过度矫正）。

R12 配对测试的结论（`PROGRESS.md`）：K 被选 4/20（BF₁₀=10.3），判者理由一致说它
"句子过碎""每句另起一行""少逗号"。而人类落点是：
    逗号/句 中位 1.40（P10 0.79 / P90 2.37）
    句长 CV 中位 0.79（P10 0.53 / P90 1.07）
    段均长 中位 95.9（P10 52 / P90 184）
K 臂实测：逗号/句 1.00（偏低）、CV 0.43（带外↓）、段均长 115（带内）。
E 臂（逗号/句 1.47、CV 0.72、段均长 109）几乎正对——所以 R13 的目标是"E 的节奏，
但用定性语言描述，不给数字"。

用法：python code/make_r13_batch.py → results/prompts_r13/{s1..s4}l.txt（8 份 = 4 场景 × 2）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from make_r1_batch import BASE as BASE_R1, SCENE as SCENE_R1      # noqa: E402

RES = ROOT / "results"
PROMPT_DIR = RES / "prompts_r13"
PREM = RES / "prompts_r6" / "_premises.json"
REPS = 2

L_BLOCK = """

【分段】
全篇八段上下。每段的平均长度在一百字左右。有的段只有一两句话，有的段长一些——
不要每段都一样长。

【句长】
句子的长短要拉开。有的一句话四五十个字，中间一两个逗号；有的一句话只有两三个字，
说完就句号。不要写成每句都差不多长、读起来一个节奏。

【断句】
多数句子一到两个逗号，偶尔三个。一串逗号连到段尾的写法少用。

【用词】
不要老用同一个动作词推进（看、听、想、感觉），换更具体、少见的动词。
「……里」「……上」「……中」这类方位说法少用一些。
「得」「把」「被」这类字少用。

【语气】
人物在判断、拿不准、心里估量的时候，把这些写出来，不要都写成确凿的陈述。
破折号和省略号按语气用：话被截断、念头被打断的地方就用，没有就少用。
问号和感叹号不必刻意回避。

【标点】
对话一律用中文双引号“”，不要用「」。
"""

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

FORBIDDEN = ("≤", "≥", "千字", "百分之", "区间", "目标档", "自检")


def main() -> int:
    prem = json.loads(PREM.read_text(encoding="utf-8"))
    PROMPT_DIR.mkdir(parents=True, exist_ok=True)
    for sid, scene in prem.items():
        body = BASE_R1.replace(SCENE_R1, scene) + L_BLOCK
        hit = [w for w in FORBIDDEN if w in body]
        if hit:
            raise SystemExit(f"!! {sid}l 含数字/自检类措辞：{hit}")
        (PROMPT_DIR / f"{sid}l.txt").write_text(body, encoding="utf-8")
    n = len(list(PROMPT_DIR.glob("s*l.txt")))
    print(f"{n} 份 L 臂提示词 → {PROMPT_DIR}（约 {len(BASE_R1) + len(L_BLOCK)} 字，无数字/无自检）")
    print(f"生成量：{n} 场景 × {REPS} = {n * REPS} 份")
    return 0


if __name__ == "__main__":
    sys.exit(main())
