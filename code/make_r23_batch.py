# -*- coding: utf-8 -*-
"""R23 · 两处已量化的病，用结构装置治，不用配额。

诊断（人类 4 篇原文 vs E 臂，见 PROGRESS §二十七）：
  ① 「光/声/尘 → 落到人身上」模板段：人类 3.6%，E 臂 22.8%（6 倍）
     —— E 每五个段落就有一段落进同一个模子。
  ② 段末短句（<10 字）：人类 58.6%，E 臂 25.1%；段末句/段均长 人类 0.50，E 0.80
     —— 人靠短句把段落"落"下来，E 的收尾拖长、落不住。

两个新臂（都基于 E，只加装置，不加数值区间）：
  N1 = E + 【描写引出】+【段落收束】
       描写必须由人物手上的动作引出；不许以光源/声音/影子起句写环境；
       每段最后一句不超过八个字，且必须是动作或对白，不许是景物。
  N2 = N1 + 【禁用词】
       全篇不许出现「灯/光柱/光/影子/尘/灰/嗡鸣」这些词（连词带物一起禁）。

Tier-1 目标：模板段% ≤ 6、段末<10字% ≥ 45、句长CV ≥ 0.60。

【2026-12-02 作废声明（M-A R1）】上面两处引用的「人类段末<10字 = 58.6%」**已作废**：
它来自 24 窗口基准；200 窗口非重叠重算后的真值是 **L 带中位 33.33（P10 0 / P90 66.92）、
H 带中位 34.89**（`results/gate.json`、`results/h_band_windows.json`）。
因此本文件里「段末<10字% ≥ 45」这个 prompt 目标**严于真实人类中位**（45 在 L 带是 P71）。
本文件是 R23 那一批的历史产物，**为保持可复现而冻结、不重发 prompt**；新臂不得再引用
58.6% 或 ≥45，改用 `code/gate_axes.py` + `results/gate.json` 的口径。

用法：python code/make_r23_batch.py → results/prompts_r23/{s1..s4}{n1,n2}.txt
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r7"
OUT = ROOT / "results" / "prompts_r23"

FIX = """

【描写怎么进来】
不要以光源、影子、声音、灰尘这些东西开头写环境，一段里也不许先写景再写人。
要写环境，就让人物手上先有个动作，环境从那动作里被带出来一下，一句就够。

【段落怎么收】
每一个自然段的最后一句都不超过八个字，而且必须是一个动作或者一句对白，
不许用景物、不许用意象、不许用判断句收尾。
"""

BAN = """

【这些词全篇不许出现】
灯、灯光、光柱、光、影子、影、灰尘、尘、灰、嗡鸣、风扇、闪烁、忽明忽暗。
（换成别的东西来写，别用这十一类词。）
"""

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for sid in ("s1", "s2", "s3", "s4"):
        base = (SRC / f"{sid}e.txt").read_text(encoding="utf-8").rstrip()
        (OUT / f"{sid}n1.txt").write_text(base + FIX, encoding="utf-8")
        (OUT / f"{sid}n2.txt").write_text(base + FIX + BAN, encoding="utf-8")
    print(f"8 份（4 场景 × N1/N2）→ {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
