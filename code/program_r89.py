# -*- coding: utf-8 -*-
"""R89：材料质量对照 —— 刘慈欣干净语料窗口 vs excerpts_r27b 片段，H 问句，24 对双向。

若语料窗口大幅胜出，说明 excerpts_r27b 的质量问题（OCR 损坏）足以解释此前的
"生成臂在 H 下胜真人"这一反常结果。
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
Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"


def r89(doc):
    liu = windows_from(LIU.read_text(encoding="utf-8", errors="ignore"), 26)
    ex = [p for p in sorted((ROOT / "results" / "excerpts_r27b").glob("r27b_q*_0.md"))]
    n = min(len(liu), len(ex), 12)
    pairs = [(f"liu{i}-ex{i}", liu[i], ex[i].read_text(encoding="utf-8")) for i in range(n)]
    print(f"  语料窗口 {len(liu)}，片段 {len(ex)}，配对 {len(pairs)}")
    P.run(doc, "R89h", pairs, {"Q": Q_H}, "deepseek-flash", "语料 vs 片段（H）")
    P.run(doc, "R89l", pairs, {"Q": Q_L}, "deepseek-flash", "语料 vs 片段（L）")


if __name__ == "__main__":
    r89(P.load())
