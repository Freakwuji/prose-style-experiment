# -*- coding: utf-8 -*-
"""R22 · M7：抬高句长 CV，但**不许写四字以下的独立句**。

R21 的教训（plans/20 §5）：
  M6 用"独立的两个三字短句"把 CV 抬到 0.91，七轴里六轴过审，
  但判者按 3/16 = 18.8% 判负（p=0.021，BF₁₀=6.9）。
  原因是它抬 CV 的方式人类不用：人类语料 ≤4 字独立句占比中位 **0%**（P90 8.4%），M6 做到 18.8%。

M7 改成"中等短句 + 长句交替"：
  每段至少一句**六到八个字**的短句（单独成句，但不得短于六字），
  紧跟着一句四十字以上的长句；不许出现四字以下的独立句；
  不许连续三句长度接近。

只替换 E 的两个句长配额块（【句子长短要拉开】【长短句配比】），其余全留，保持单变量。

Tier-1 判据（当前口径：只按 。！？ 断句）：
  句长CV ∈ [0.52, 0.89] 且 ≤4字句% ≤ 8.37% 且 均|z| ≤ 0.65（不劣于 E）。

用法：python code/make_r22_batch.py → results/prompts_r22/{s1..s4}m7.txt
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r7"
OUT = ROOT / "results" / "prompts_r22"
DROP = ["句子长短要拉开", "长短句配比"]

RHYTHM = """

【长短句参差】
每一段里至少要有一句六到八个字的短句，单独成句，紧跟着再有一句四十字以上的长句；
短句不许短于六个字，全篇不许出现四个字以下的独立成句。
不许连续三句长度差不多，写到第三句就要换一次长短。
对白可以短，但也要带上说话人或动作，不要只剩两个字的独句。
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
        (OUT / f"{sid}m7.txt").write_text(body, encoding="utf-8")
        print(f"  {sid}m7: 保留 {len(keep)} 块，删 {len(DROP)} 个句长配额块，加中短句装置")
    print(f"\n4 份 → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
