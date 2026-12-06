# -*- coding: utf-8 -*-
"""分场景成品率（只读缓存），用于和 `408` 的同场景换题干幅度对照。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
rows = json.loads((ROOT / "results" / "qa_p3_docs.json").read_text(encoding="utf-8"))["rows"]
print("rows %d ／ arms %d" % (len(rows), len({r["arm"] for r in rows})))
for s in (1, 2, 3, 4):
    g = [r for r in rows if r["scene"] == s]
    if not g:
        continue
    lo = sum(1 for r in g if 600 <= r["len"] <= 900)
    cl = sum(1 for r in g if 600 <= r["len"] <= 900 and r["C3"] == 0)
    print("scene%d n=%5d  长度门 %.1f%%  干净稿 %.1f%%" % (s, len(g), 100.0 * lo / len(g), 100.0 * cl / len(g)))
