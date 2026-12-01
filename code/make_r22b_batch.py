# -*- coding: utf-8 -*-
"""R22b · M7b：M7 + 一句"长句里用逗号带分句"，修掉 M7 唯一的出带轴。

M7 的 Tier-1：6/7，均|z| 0.63（略优于 E 的 0.65），唯一挂在【逗号/句】= 1.35
（人类 P10 1.52）。原因是它删掉了 E 里那句"长句中间可以带两三个分句"，
于是句子变短、逗号变少。

M7b 把这一句加回装置里（不是加数值配额，只是允许/鼓励长句带分句）：
  长句里用逗号把两三个分句连起来，不要为了写短就到处砸句号。

Tier-1 判据（与 M7 相同）：7/7 过审，且 均|z| ≤ 0.65。

用法：python code/make_r22b_batch.py → results/prompts_r22b/{s1..s4}m7b.txt
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r7"
OUT = ROOT / "results" / "prompts_r22b"
DROP = ["句子长短要拉开", "长短句配比"]

RHYTHM = """

【长短句参差】
每一段里至少要有一句六到八个字的短句，单独成句，紧跟着再有一句四十字以上的长句；
短句不许短于六个字，全篇不许出现四个字以下的独立成句。
长句里用逗号把两三个分句连起来，一逗到底也可以，不要为了写短就到处砸句号。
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
        (OUT / f"{sid}m7b.txt").write_text(body, encoding="utf-8")
        print(f"  {sid}m7b: 保留 {len(keep)} 块 + 中短句装置 + 逗号带分句")
    print(f"\n4 份 → {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
