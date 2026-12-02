# -*- coding: utf-8 -*-
"""R56–R58：承重结论加功效。

R56 r44 vs t，L 问句，n_per=4（约 32 对 × 双向 = 64 次）
R57 r44 vs d（deepseek 臂），16 对 × 双向 = 32
R58 r44 vs q（qwen-27b 臂），16 对 × 双向 = 32
R59 real vs r44，H 问句，24 对 × 双向 = 48（收紧"r44 比真人更像人"）
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P
P.S28 = ROOT / "results" / "samples_r28"  # noqa: E402


def r56(doc):
    P.run(doc, "R56", P.build_pairs(P.r44_files(), P.tfiles(), n_per=4, limit=32),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "r44")


def r57(doc):
    d = [P.S28 / f"s{i}d.md" for i in range(1, 7) if (P.S28 / f"s{i}d.md").exists()]
    P.run(doc, "R57", P.build_pairs(P.r44_files(), d, n_per=2, limit=16),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "r44")


def r58(doc):
    q = [P.S28 / f"s{i}q.md" for i in range(1, 7) if (P.S28 / f"s{i}q.md").exists()]
    P.run(doc, "R58", P.build_pairs(P.r44_files(), q, n_per=2, limit=16),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "r44")


def r59(doc):
    P.run(doc, "R59", P.build_pairs(P.real_files(), P.r44_files(), n_per=1, limit=24),
          {"H": P.FRAMES["H"]}, "deepseek-flash", "real")


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R56", "R57", "R58", "R59"]
    doc = P.load()
    for r in rounds:
        fn = {"R56": r56, "R57": r57, "R58": r58, "R59": r59}.get(r)
        if fn:
            fn(doc)
