# -*- coding: utf-8 -*-
"""列出三连短「小句」链（与 gate_axes 同口径：句内以标点切分、每段 clean_len<=8 连续 3 个）。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from gate_axes import CLAUSE, clean_len              # noqa: E402

for arg in sys.argv[1:]:
    p = Path(arg)
    t = re.sub(r"\s", "", p.read_text(encoding="utf-8-sig", errors="replace"))
    print(f"\n=== {p.name}")
    for s in re.split(r"(?<=[。！？…])", t):
        if not s:
            continue
        cl = [c for c in CLAUSE.findall(s)]
        run = 0
        hit = []
        for c in cl:
            if clean_len(c) <= 8:
                run += 1
                hit.append(c)
                if run == 3:
                    print(f"  [{s[:60]!r}]  链: {hit[-3:]}")
                    break
            else:
                run = 0
                hit = []
