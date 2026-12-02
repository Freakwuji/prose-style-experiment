# -*- coding: utf-8 -*-
"""R119：整篇判读（保留换行）—— 此前的 480 字窗口抹掉了段落/对话行结构。

对照：真人刘整段（约 1200 字，含换行）vs d_uneven 整篇（约 1200 字，含换行）。
问 L（像刘）与 H（像人）。若整篇判读与窗口判读结论不同 ⇒ 窗口判读漏掉了关键格式信号。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
S66 = ROOT / "results" / "samples_r66"


def trim_to_sentence(t: str, limit: int = 1250) -> str:
    if len(t) <= limit:
        return t
    cut = t[:limit]
    m = list(re.finditer(r"[。！？…]", cut))
    return cut[:m[-1].end()] if m else cut


def r119(doc):
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    reals = []
    for i in range(14):
        seg = raw[i * 7000:i * 7000 + 1600]
        if len(seg) >= 1200:
            reals.append(trim_to_sentence(seg))
    gens = [trim_to_sentence(p.read_text(encoding="utf-8")) for p in sorted(S66.glob("s*du.md"))]
    n = min(len(reals), len(gens), 12)
    pairs = [(f"doc{i}", reals[i], gens[i]) for i in range(n)]
    print(f"  配对 {n}；真人平均 {sum(len(a) for _,a,_ in pairs)/n:.0f} 字，"
          f"生成平均 {sum(len(b) for _,_,b in pairs)/n:.0f} 字")
    P.run(doc, "R119L", pairs, {"L": Q_L}, "deepseek-flash", "真人整篇 vs d_uneven 整篇（L）")
    P.run(doc, "R119H", pairs, {"H": Q_H}, "deepseek-flash", "真人整篇 vs d_uneven 整篇（H）")


if __name__ == "__main__":
    r119(P.load())
