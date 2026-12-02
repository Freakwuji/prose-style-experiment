# -*- coding: utf-8 -*-
"""R90：复核 H 问句的三方循环（全新配对，避免同一批窗口的偶然性）。

边 1：r44 vs 片段(excerpts_r27b)     —— 此前 r44 胜 79%
边 2：语料(corpus) vs r44           —— 此前语料胜 100%
边 3：片段 vs 语料                  —— 此前片段胜 70.8%
若三条边同向复现 ⇒ H 问句不构成传递性刻度（偏好循环）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU, windows_from  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
EX = ROOT / "results" / "excerpts_r27b"


def r90(doc):
    liu = windows_from(LIU.read_text(encoding="utf-8", errors="ignore"), 40)
    liu2 = liu[14:]                                    # 换一批语料窗口
    ex = sorted(EX.glob("r27b_q*_1.md"))               # 换一批片段（_1 组）
    r44 = P.r44_files()
    n1 = min(len(ex), len(r44), 12)
    p1 = [(f"r{i}-e{i}", r44[i], ex[i].read_text(encoding="utf-8")) for i in range(n1)]
    n2 = min(len(liu2), len(r44), 12)
    p2 = [(f"c{i}-r{i}", liu2[i], r44[i]) for i in range(n2)]
    n3 = min(len(ex), len(liu2), 12)
    p3 = [(f"e{i}-c{i}", ex[i].read_text(encoding="utf-8"), liu2[i]) for i in range(n3)]
    P.run(doc, "R90a", p1, {"Q": Q_H}, "deepseek-flash", "r44 vs 片段")
    P.run(doc, "R90b", p2, {"Q": Q_H}, "deepseek-flash", "语料 vs r44")
    P.run(doc, "R90c", p3, {"Q": Q_H}, "deepseek-flash", "片段 vs 语料")


if __name__ == "__main__":
    r90(P.load())
