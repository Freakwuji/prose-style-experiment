# -*- coding: utf-8 -*-
"""R103：d vs r44 在「具体性」问句下（S）—— 换模型带来的优势是否来自"更具体"。

S 问句：「哪一段包含更多具体、可核验的事实或细节？」
若 d 胜率与 L 问句（70.3%）接近，说明模型优势至少部分体现在具体性上；
若 d 在 S 上打平或落后，则优势是别的东西（语感/句式）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

Q_S = "下面两段中文小说片段，哪一段包含更多具体、可核验的事实或细节？只回答 A 或 B。"
S28 = ROOT / "results" / "samples_r28"


def r103(doc):
    d = [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()]
    P.run(doc, "R103", P.build_pairs(P.r44_files(), d, n_per=2, limit=16),
          {"S": Q_S}, "deepseek-flash", "r44")


if __name__ == "__main__":
    r103(P.load())
