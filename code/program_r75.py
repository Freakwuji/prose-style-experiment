# -*- coding: utf-8 -*-
"""R75：real vs d_spec（L，24 对双向）—— 补完与真人的差距表
R78：第二判者 qwen-flash 复核 d_uneven vs d（L，16 对双向）
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

S28 = ROOT / "results" / "samples_r28"
OUT69 = ROOT / "results" / "samples_r69"
OUT66 = ROOT / "results" / "samples_r66"


def r75(doc):
    ds = sorted(OUT69.glob("s*ds.md"))
    P.run(doc, "R75", P.build_pairs(P.real_files(), ds, n_per=1, limit=24),
          {"L": P.FRAMES["L"]}, "deepseek-flash", "real")


def r78(doc):
    du = sorted(OUT66.glob("s*du.md"))
    d = [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()]
    P.run(doc, "R78", P.build_pairs(du, d, n_per=2, limit=16),
          {"L": P.FRAMES["L"]}, "qwen-flash", "d_uneven", pace=1.5)


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R75", "R78"]
    doc = P.load()
    for r in rounds:
        {"R75": r75, "R78": r78}.get(r, lambda _: None)(doc)
