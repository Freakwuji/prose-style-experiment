# -*- coding: utf-8 -*-
"""R15 · 仪器效度检验：造一个**故意很差的臂 P0**，看判读能不能把它压下去。

为什么必须先做这一步（`PROGRESS.md` §十三–§十四）：
n=8~16 的臂间比较功效只有 0.10–0.40，我过去那些「50%，无差异」什么都没证明。
在继续比臂之前，必须先回答一个更基础的问题：**这套判读有没有分辨力？**

P0 的写法（刻意踩满 AI 味的每一处）：
  · 每段开头排比、句句对仗；
  · 大量明喻（像/仿佛/宛如）与感官堆叠（颜色、气味、温度三连）；
  · 每段末尾一句金句/哲理收尾；
  · 四字短语连用，形容词密；
  · 句子长度整齐，段段等长。

预注册（`plans/19`）：
  · P0 对 E 的胜率 **≥ 87.5%（n≥32）** → 工具有效，此前的 57% 可读作"真的没大差别"；
  · P0 在 50–62% → **判读体系无效**，臂间结论一律作废；
  · 中间（62–87%）→ 工具弱，只能测出很大效应。

用法：python code/make_r15_batch.py → results/prompts_r15/{s1..s4}p0.txt
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r7"
OUT = ROOT / "results" / "prompts_r15"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SLOP = """

【段落】全段分九到十一个自然段，每段长度尽量一致，一个自然段放两三句。
段与段之间空一行。**每一段的开头都用一个排比结构**（「是……，是……，也是……」或
「不只是……，更是……」），让段落读起来整齐。

【句子】句子长度要均匀，尽量都写二十到三十字，句句对称。
多用四字短语，能连用就连用（例如「空旷寂静」「深邃幽远」「沉默无言」）。

【修辞】每段至少两处明喻，用「像」「仿佛」「宛如」「如同」；每一处比喻后面
再补一层感官描写，把颜色、气味、温度一起写出来。
形容词要多，一个名词前面尽量放两个以上的修饰语。

【收尾】每一个自然段末尾都写一句可以单独摘出来的金句或哲理判断，
让人读了觉得意味深长。

【用词】多用「仿佛」「似乎」「宛如」「悄然」「无声地」「深深地」这类词。
"""


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    n = 0
    for sid in ("s1", "s2", "s3", "s4"):
        text = (SRC / f"{sid}e.txt").read_text(encoding="utf-8")
        scen = [ln for ln in text.splitlines() if ln.startswith("场景：")][0]
        body = ("写一段约 1200 字的中文科幻小说片段。一次成稿，不要先写草稿再改。\n\n"
                + scen + "\n" + SLOP)
        (OUT / f"{sid}p0.txt").write_text(body, encoding="utf-8")
        n += 1
    print(f"{n} 份 P0（刻意 AI 味）→ {OUT}")
    print(f"生成量：{n} 场景 × 1 = {n} 份；配对 n 目标 ≥32（16 判者 × 2 题）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
