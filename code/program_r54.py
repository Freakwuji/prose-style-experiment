# -*- coding: utf-8 -*-
"""R48–R51：稳定性、机制检查、第三判者、真人差距收紧。

R48 r44 vs t，L 问句，换窗口（每样本 3 窗）→ 32 次  稳定性
R49 r44 vs t，S 问句（"更多具体可核验的事实/细节"）→ 32 次  机制检查
R50 r44 vs t，L 问句，判者 qwen-27b → 32 次  第三判者
R51 real vs r44，L 问句，24 对 → 48 次  与真人的差距
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

S = {"S": "下面两段中文小说片段，哪一段包含更多具体、可核验的事实或细节？只回答 A 或 B。"}


def r48(doc):
    pairs = P.build_pairs(P.r44_files(), P.tfiles(), n_per=3, limit=16)
    P.run(doc, "R48", pairs, {"L": P.FRAMES["L"]}, "deepseek-flash", "r44")


def r49(doc):
    pairs = P.build_pairs(P.r44_files(), P.tfiles(), n_per=2, limit=16)
    P.run(doc, "R49", pairs, S, "deepseek-flash", "r44")


def r50(doc):
    pairs = P.build_pairs(P.r44_files(), P.tfiles(), n_per=2, limit=16)
    P.run(doc, "R50", pairs, {"L": P.FRAMES["L"]}, "qwen-27b", "r44", pace=1.5)


def r51(doc):
    pairs = P.build_pairs(P.real_files(), P.r44_files(), n_per=1, limit=24)
    P.run(doc, "R51", pairs, {"L": P.FRAMES["L"]}, "deepseek-flash", "real")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R48", "R49", "R50", "R51"]
    doc = P.load()
    for r in rounds:
        fn = {"R48": r48, "R49": r49, "R50": r50, "R51": r51}.get(r)
        if fn:
            fn(doc)
