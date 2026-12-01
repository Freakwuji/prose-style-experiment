# -*- coding: utf-8 -*-
"""R1 的**唯一一次**改措辞重试（预注册 H1b → 允许再试一次）。

失败原因不是「模型不愿写对白」，而是 B 块把对白天花板写死了：
「一段以引号开头、整段不超过四十字」→ 2 段 × 40 字 = 80 字 ≈ 1150 字的 **7%**，
而人类在 20–30%。实测 B 中位 3.3%、安慰剂 C 反而 7.1%。

→ 本版按**字数预算**下指令（与判据同口径），不再按段落数下指令。

用法：python code/make_r1c_batch.py
产出：results/prompts_r1c/{b21..b26}.txt + _meta.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from make_r1_batch import BASE      # 同一个底座，只有对白块不同  # noqa: E402

OUT = ROOT / "results" / "prompts_r1c"
N = 6

DLG2 = """
【对白】
这一段里有两个人对着说话，用双引号把说的话括起来。
两个人的全部对话加起来要占全段字数的两成到三成——一千二百字的稿子里，
说话的部分合计二百五十到三百五十字，不计标点。
对话分五到八个自然段，每段里说的话合起来十到六十字。
引语前后带上「说」「问」「答」这类动词，或者把动作写在引语后面。
不要把一句客套话当对白交差：两个人要就那件对不上的事来回说上几次。

【段落】上面说的自然段，全段合计十到十四个。
"""

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {}
    text = BASE + DLG2
    for i in range(1, N + 1):
        stem = f"b2{i}"
        (OUT / f"{stem}.txt").write_text(text, encoding="utf-8")
        meta[stem] = {"arm": "B2", "scene": "s1", "rep": i}
    (OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    print(f"B2 臂 {N} 份 → {OUT}；提示词 {len(text)} 字（底座 {len(BASE)} + 对白块 {len(DLG2)}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
