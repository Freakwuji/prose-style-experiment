# -*- coding: utf-8 -*-
"""R18 · M5 = E + 【修饰密度】抑制块（第一次试图**打赢** E，而不是消融）。

依据（`PROGRESS.md` §十九）：五份消融/正对照里唯一稳定的大效应是"修饰密度"——
P0（刻意排比+堆比喻+段末金句）被压到 0/8，判者的自由理由也反复只说这一件事。

M5 在 E 的完整提示词后面追加一块：

【修饰密度】全段不要用「像」「仿佛」「宛如」「如同」「似的」这些比喻词；
不要写颜色、气味、温度三样一起的感官串；每个自然段最多用一个形容词修饰语；
段末不要写可以单独摘出来的金句，就停在一个动作或一句对白上。

预注册（plans/19）：M5 对 E ≥ 12/16（65%，双侧显著）→ 首次胜过冠军臂；
≤ 8/16 → 该轴在配对判读里压不住 E 的其他成分。

用法：python code/make_r18_batch.py → results/prompts_r18/{s1..s4}m5.txt
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r7"
OUT = ROOT / "results" / "prompts_r18"

BAN = """

【修饰密度】
全段不要用「像」「仿佛」「宛如」「如同」「似的」这些比喻词，一个也不要用。
不要写颜色、气味、温度三样一起的感官串。
每个自然段最多用一个形容词修饰语，能不用就不用。
段末不要写可以单独摘出来的金句，就停在一个动作或一句对白上。
"""

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    n = 0
    for sid in ("s1", "s2", "s3", "s4"):
        body = (SRC / f"{sid}e.txt").read_text(encoding="utf-8").rstrip() + BAN
        (OUT / f"{sid}m5.txt").write_text(body, encoding="utf-8")
        n += 1
    print(f"{n} 份 M5（E + 抑制修饰块）→ {OUT}")
    print(f"生成量：{n} 份；配对 n=16（8 判者 × 2 题，正反双版本）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
