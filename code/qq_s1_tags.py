"""找 s1 上**≥2 批**（≥400 文件）的配置，用于 P101 用 `p` 复筛（`plans/381`）。"""
from __future__ import annotations

import collections
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
POOL = ROOT / "results" / "pool_n19"
SC = re.compile(r"^(s\d)")

rows = []
for d in POOL.iterdir():
    if not d.is_dir():
        continue
    fs = list(d.glob("*.md"))
    if not fs:
        continue
    c = collections.Counter(SC.match(f.name).group(1) for f in fs if SC.match(f.name))
    rows.append((d.name, len(fs), dict(sorted(c.items()))))

s1 = [(n, k, c) for n, k, c in rows if list(c) == ["s1"] and k >= 400]
s1.sort(key=lambda x: -x[1])
print("s1 单场景且 ≥400 文件的 tag：%d 个" % len(s1))
for n, k, c in s1[:25]:
    print("  %-24s %5d  ⇒ %d 批" % (n, k, k // 200))
print("\n已知基线：p64L_200 / p72L_200 / lean6_b2_200 / lean6_b3_200（lean6，4 批）")
