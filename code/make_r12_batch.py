# -*- coding: utf-8 -*-
"""R12 · K 臂：**去数字 + 表面配平**（外部信源 10 §一 / §九-1，11 §一.7）。

三件事同时做，都有出处：
1. **一个数字都不给**（l-blind）：旧配方写「得≤2 处」「把被≤4 处」「方位十留四」「。≤28/千字」
   「立场 3–5/千字」「破折 4–6/千字」「字种≥420」——这些数正是判据用的轴（criterion contamination）。
   改成定性描述。
2. **删掉自检条款**：内禀自检是负债（Huang 等 ICLR 2024，CommonSenseQA 75.8→38.1）。
3. **表面配平**：段均长按人类真实带（刘慈欣 100.7 / 何夕 75.1）定成「平均一百字上下」，
   而不是 R9 那个错靶的 150–250；引号统一 `“”`（`check_packet_symmetry.py` 查出
   「」/“”混用是 21 处不对称里的 4 处）。

用法：python code/make_r12_batch.py
产出：results/prompts_r12/{s1..s4}k.txt ＋ _meta.json（12 份 = 4 场景 × 3 重复）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from make_r1_batch import BASE as BASE_R1, SCENE as SCENE_R1     # noqa: E402
from make_r7_batch import E_BLOCK                                  # noqa: E402

RES = ROOT / "results"
PROMPT_DIR = RES / "prompts_r12"
PREM = RES / "prompts_r6" / "_premises.json"
REPS = 3

# 只保留 E 块里"不给数字"的那部分语义：不照抄 E 块，因为它含「十处里最多留四处」这类数值。
K_BLOCK = """

【分段】
全篇分八段上下。每段的平均长度在一百字左右——有的段只有两三句话，有的段长一些；
不要每段都一样长，也不要写成一大片。

【断句】
一句话里最多两个逗号。想接着说下去，就把句号放在那里，另起一句。
逗号连成一长串、一路读到段尾的写法不要。

【用词】
不要老用同一个动作词推进（看、听、想、感觉），换具体的、少见的动词。
「……里」「……上」「……中」这类方位说法少用一些，非用不可时才用。
「得」「把」「被」这类字少用。

【语气】
叙述里要有猜测和估量：人物在判断、叙述者拿不准的地方，写出来。
破折号和省略号按语气用，话被截断、念头被打断的地方就用。
问号和感叹号不必刻意回避。

【标点】
对话一律用中文双引号“”，不要用「」。
"""

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

FORBIDDEN = ("≤", "≥", "每千字", "千字", "百分之", "区间", "目标档", "自检")


def main() -> int:
    prem = json.loads(PREM.read_text(encoding="utf-8"))
    PROMPT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {}
    for sid, scene in prem.items():
        stem = f"{sid}k"
        body = BASE_R1.replace(SCENE_R1, scene)
        if SCENE_R1 in body:
            raise SystemExit("!! SCENE_R1 未被替换净")
        text = body + K_BLOCK
        hit = [w for w in FORBIDDEN if w in text]
        if hit:
            raise SystemExit(f"!! {stem} 仍含数字/自检类措辞：{hit}")
        (PROMPT_DIR / f"{stem}.txt").write_text(text, encoding="utf-8")
        meta[stem] = {"arm": "K", "scene": sid, "reps": REPS}
    (PROMPT_DIR / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    n = sum(1 for _ in PROMPT_DIR.glob("s*k.txt"))
    print(f"{n} 份 K 臂提示词 → {PROMPT_DIR}（每份约 {len(BASE_R1) + len(K_BLOCK)} 字，无数字、无自检）")
    print(f"生成量：{n} 场景 × {REPS} 重复 = {n * REPS} 份")
    return 0


if __name__ == "__main__":
    sys.exit(main())
