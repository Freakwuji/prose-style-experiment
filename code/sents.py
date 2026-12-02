# -*- coding: utf-8 -*-
"""句级诊断：句长、≤4 字句、连续三个 ≤8 字分句、把/得 出处。"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import gate_axes as G  # noqa: E402
from gate_axes import CLAUSE, SENT, clean_len  # noqa: E402

t = Path(sys.argv[1]).read_text(encoding="utf-8")
flat = re.sub(r"\s", "", t)
sents = [s for s in SENT.split(flat) if s]
print(f"句数 {len(sents)}  句长 {[clean_len(s) for s in sents]}")
print(f"≤4 字句：{[s for s in sents if clean_len(s) <= 4]}")
runs = []
for s in sents:
    run = 0
    for c in CLAUSE.findall(s):
        if not G.CJK.search(c):
            continue
        if clean_len(c) <= 8:
            run += 1
            if run == 3:
                runs.append(s)
                break
        else:
            run = 0
print(f"三短连排句 {len(runs)} 条：")
for r in runs:
    print("   ", r)
for ch in "得把里两":
    print(f"{ch} ×{flat.count(ch)}")
