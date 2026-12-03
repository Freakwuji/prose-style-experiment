# -*- coding: utf-8 -*-
"""R103 装置：在 R102（N4 + 三条规定性缺陷规则）上再补三条**体例**规则。

为什么要这三条：R102 盲写把三类缺陷压回带内，却在闸门上新出 3–4 轴，全部集中在
「段数太多（15/18/21，带 4–13）」「逗号/句太低（1.05–1.42，P10=1.57）」「三短链超标」。
这三条恰好是 R101 当年**看着偏离清单**才改对的（`plans/31` §37）。

所以 R103 是一次最小对照：**只补这三条定性说法，仍然不给任何数值**，
看闸门能不能自己回到带内。能回 ⇒ 清单可以被定性规则替代；不能回 ⇒ 清单不可替代。

用法：python -X utf8 code/make_prompts_r103.py
输出：results/prompts_r103/s1n14.txt、s2n14.txt
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SRC = ROOT / "results" / "prompts_r102"
DST = ROOT / "results" / "prompts_r103"

ADD = """

【体例三条（上一轮写出来的毛病）】

四、全段只要九到十一个自然段。
上一轮很多稿子一口气分了十五段以上，一段只有一两句，读起来像提纲。
把相邻的短段并起来：同一件事、同一个时刻的，就写在同一段里。

五、句子要长一点，逗号要用够。
不要把一句话拆成好几个句号——该用逗号的地方就用逗号，一句里平均要有将近两个逗号。
   错例：他抬手。看了看表。又放下。表针不动。
   对例：他抬手看了看表，表针不动，又放下了。
全段的句子以中长句为主，句号只放在真正说完的地方。

六、两三个字的短句全段最多三处，而且不要连着出现。
短句是用来顿一下的，连着三句都短，节奏就碎了。
"""


def main() -> int:
    DST.mkdir(parents=True, exist_ok=True)
    for n in (1, 2):
        base = (SRC / ("s%dn13.txt" % n)).read_text(encoding="utf-8")
        text = base.rstrip() + ADD
        dst = DST / ("s%dn14.txt" % n)
        dst.write_text(text, encoding="utf-8")
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        print("s%dn14.txt  %d 字  sha16=%s  （= N4 + 三条缺陷 + 三条体例）" % (n, len(text), sha))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
