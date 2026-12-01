# -*- coding: utf-8 -*-
"""R21 · M6：只修**句长 CV**，用"装置"而不是"配额"。

背景（Tier-1 审计，200 窗口人类分布）：
  人类句长 CV：P10 0.63 / 中位 0.86 / P90 1.12。
  我的全部 7 个臂（28 份样本）CV 中位约 0.50，**系统性偏低**；臂内 σ 0.05–0.20
  与臂间差同量级，所以"哪个臂 CV 更好"不可信，但"我的输出整体太平"是稳的。

为什么不用配额：E 里已经有"二十五到三十句、4 句短句、5 句长句"这类配额，CV 仍只有 0.59；
M4（全删约束）反而 0.76。**配额不解决这个问题，可能还在抹平节奏。**
所以 M6 把 E 里所有"句数/句长"配额删掉，换成三条**可执行的装置**（不含数值区间）：

  1. 每段里至少有一句只有两三个字，紧跟着一句四十多个字；
  2. 不许出现连续三句长度差不多；
  3. 对白可以只有两个字，叙述句可以一逗到底。

其余全部保留 E（含负面清单），以便与 E 单变量对比。

Tier-1 判据（先看这个，不过就不花判者钱）：
  4 份样本的句长 CV 均值 ≥ 0.63（人类 P10），且均|z| ≤ 1.0。

用法：python code/make_r21_batch.py → results/prompts_r21/{s1..s4}m6.txt
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r7"
OUT = ROOT / "results" / "prompts_r21"
DROP = ["句子长短要拉开", "长短句配比"]

RHYTHM = """

【长短句参差】
每一段里至少要有一句只有两三个字，紧接着又有一句四十多个字，不许把短句攒在开头、
长句攒在结尾，让它们散在段里。
不许出现连续三句长度差不多的情况，写到第三句就换一次长短。
对白允许只有两个字；叙述句可以一逗到底，中途不断句。
"""

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def split_blocks(text: str):
    lines = text.splitlines()
    head, cur, out = [], None, []
    for ln in lines:
        m = re.match(r"^【([^】]+)】", ln.strip())
        if m:
            if cur:
                out.append(cur)
            cur = [m.group(1), ln]
        elif cur:
            cur[1] += "\n" + ln
        else:
            head.append(ln)
    if cur:
        out.append(cur)
    return head, [(n, b.strip()) for n, b in out]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for sid in ("s1", "s2", "s3", "s4"):
        head, bl = split_blocks((SRC / f"{sid}e.txt").read_text(encoding="utf-8"))
        names = [x for x, _ in bl]
        miss = [d for d in DROP if d not in names]
        if miss:
            raise SystemExit(f"!! {sid} 缺块 {miss}（实有 {names}）")
        keep = [(x, b) for x, b in bl if x not in DROP]
        scen = [ln for ln in head if ln.startswith("场景：")][0]
        body = ("写一段约 1200 字的中文科幻小说片段。一次成稿，不要先写草稿再改。\n\n"
                + scen + "\n\n" + "\n".join(b for _, b in keep) + RHYTHM)
        (OUT / f"{sid}m6.txt").write_text(body, encoding="utf-8")
        print(f"  {sid}m6: 保留 {len(keep)} 块，删 {len(DROP)}（{'、'.join(DROP)}），加节奏装置")
    print(f"\n4 份 → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
