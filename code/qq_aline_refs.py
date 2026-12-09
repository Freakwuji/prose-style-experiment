# -*- coding: utf-8 -*-
"""列出 B 线文档里点到的 **A 线 plan** 引用（只读，用于决定是否加标注）。

A 线编号区间（按项目约定）：`plans/250–299`、`plans/440`、`plans/484–549`。
B 线正文引用它们时，读者顺着编号会翻到另一条研究线的稿子，所以要么加「A 线产物，仅供参考」
标注，要么改成引用 B 线自己的文件。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN = [
    "paper/B线/main.md",
    "paper/B线/tables.md",
    "preprint/main.md",
    "docs/rebuttal预案.md",
    "docs/投稿清单.md",
    "docs/待批实验清单.md",
    "docs/外审摘要-两页.md",
    "docs/cover-letter.md",
    "docs/trace.md",
    # PROJECT.md 不扫：它是 A/B 两条线的共享记忆，A 线引用在 A 线小节里属正常；
    # 本闸只盯「B 线的投稿面文档」，防止读者顺着编号翻到另一条线的稿子。
]
A_LINE = re.compile(r"plans/((?:25[0-9]|29[0-9]|440|48[4-9]|49[0-9]|5[0-4][0-9]))(?![\d])")


def main() -> int:
    rows = []
    for rel in SCAN:
        p = ROOT / rel
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        for m in A_LINE.finditer(text):
            ln = text[:m.start()].count("\n") + 1
            win = text[max(0, m.start() - 90):m.end() + 90].replace("\n", " ")
            marked = "A 线" in win or "A线" in win
            rows.append((rel, ln, m.group(0), marked, win))
    total = len(rows)
    unmarked = [r for r in rows if not r[3]]
    print("A 线 plan 引用 %d 处，其中已标注 %d 处、未标注 %d 处" % (total, total - len(unmarked), len(unmarked)))
    for rel, ln, tok, marked, win in (rows if "--list" in sys.argv else unmarked):
        print("  %s %s:%d  %s" % ("✅" if marked else "❌", rel, ln, tok))
        if "--list" in sys.argv:
            print("      …%s…" % win[:150])
    return 0 if not unmarked else 1


if __name__ == "__main__":
    raise SystemExit(main())
