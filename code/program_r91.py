# -*- coding: utf-8 -*-
"""R91：H 问句的材料方差 —— r44 对 excerpts_r27b 的四组片段（_0/_1/_2/_3）分别测。

_0 已有读数（R45/R59：r44 胜 79%）；本脚本补 _2、_3，并复测 _0 以确认同批材料内部稳定。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
EX = ROOT / "results" / "excerpts_r27b"


def r91(doc):
    r44 = P.r44_files()
    for tag, idx in (("r0", 0), ("r2", 2), ("r3", 3)):
        ex = sorted(EX.glob(f"r27b_q*_{idx}.md"))
        n = min(len(ex), len(r44), 12)
        pairs = [(f"{tag}q{i}", r44[i], ex[i].read_text(encoding="utf-8")) for i in range(n)]
        P.run(doc, f"R91{tag}", pairs, {"Q": Q_H}, "deepseek-flash", f"r44 vs 片段_{idx}")


if __name__ == "__main__":
    r91(P.load())
