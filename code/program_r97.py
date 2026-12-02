# -*- coding: utf-8 -*-
"""R97：补齐被 Path bug 污染的最后一组 —— 生成臂 vs 王晋康，H 问句（真文本）。

问题：H 问句下，生成臂是否也像对刘慈欣那样（92–96%）压倒另一位真实作者？
若压倒 ⇒ H 对"真人"整体偏向生成臂；若持平/落后 ⇒ H 偏向的其实是"不整齐的某些文本"。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r84 import wang_windows  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
S28 = ROOT / "results" / "samples_r28"
OUT66 = ROOT / "results" / "samples_r66"


def r97(doc):
    wang = wang_windows(12)
    arms = {
        "du": sorted(OUT66.glob("s*du.md")),
        "r44": P.r44_files(),
        "d": sorted(S28.glob("s*d.md")),
    }
    for name, files in arms.items():
        pairs = [(f"{name}{i}", files[i % len(files)], wang[i]) for i in range(12)]
        P.run(doc, f"R97{name}", pairs, {"Q": Q_H}, "deepseek-flash", f"{name} vs 王晋康（H）")


if __name__ == "__main__":
    r97(P.load())
