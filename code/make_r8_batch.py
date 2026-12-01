# -*- coding: utf-8 -*-
"""R8 · F 臂 = E 块 + 四条虚词/句法纪律（按 D 分组贡献分解的路线图开药）。

依据 `plans/14` §三 §四：D 的超标 39% 在介词类、35% 在方位后置、27% 在标点、16% 在的类；
分臂实测 **得 8.7 vs 人类 1.4（6 倍）**、**把被 9.6 vs 1.9–3.5（3 倍）**、
**里 9.8 vs 1.4–4.0**、**。38.0 vs 23.3–29.7**。
E 块已修好「那」（14.9 → 6.0）与「上中」（19.0 → 13.2），所以 F 只在 E 上加这四条。

用法：python code/make_r8_batch.py
产出：results/prompts_r8/{s1..s4}f.txt ＋ _meta.json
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
PROMPT_DIR = RES / "prompts_r8"
PREM = RES / "prompts_r6" / "_premises.json"

F_BLOCK = """

【这几处字词要克制】
不要说「亮得刺眼」「冷得发白」这种「形容词+得+补语」的写法，
整篇里这种写法最多出现两处；要表达程度就换个说法，或者干脆不形容。
「把」字句和「被」字句加起来不要超过四处，能写成主动宾就写主动宾。
「……里」「……上」「……中」这种带方位词的说法，十处里最多留四处，
不要每段都用它来收尾。
句号要少：每千字不超过 28 个。这就要求把相邻的两个碎句用逗号或者分号并起来，
一段话里连着三四句只用逗号推下去是正常的。
"""

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    prem = json.loads(PREM.read_text(encoding="utf-8"))
    if SCENE_R1 not in BASE_R1:
        raise SystemExit("!! BASE_R1 里找不到 SCENE_R1")
    PROMPT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {}
    for sid, scene in prem.items():
        stem = f"{sid}f"
        (PROMPT_DIR / f"{stem}.txt").write_text(
            BASE_R1.replace(SCENE_R1, scene) + E_BLOCK + F_BLOCK, encoding="utf-8")
        meta[stem] = {"arm": "F", "scene": sid, "rep": 1}
    (PROMPT_DIR / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    print(f"{len(meta)} 份 F 臂提示词 → {PROMPT_DIR}（每份约 {len(BASE_R1) + len(E_BLOCK) + len(F_BLOCK)} 字）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
