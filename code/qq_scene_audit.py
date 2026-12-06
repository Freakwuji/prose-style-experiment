"""查 lean6 四批的生成来源，以及是否存在**多场景**的同配置批次（`plans/376`）。"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
POOL = ROOT / "results" / "pool_n19"
SC = re.compile(r"^(s\d)")
TARGETS = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]

print("=== 目标四批的场景构成 ===")
for t in TARGETS:
    d = POOL / t
    fs = list(d.glob("*.md")) if d.is_dir() else []
    c = collections.Counter(SC.match(f.name).group(1) for f in fs if SC.match(f.name))
    print("  %-16s %4d 文件  %s" % (t, len(fs), dict(sorted(c.items()))))

print("\n=== 全库：5 场景齐全的 tag 有多少 ===")
full = []
for d in POOL.iterdir():
    if not d.is_dir():
        continue
    fs = list(d.glob("*.md"))
    c = collections.Counter(SC.match(f.name).group(1) for f in fs if SC.match(f.name))
    if len(c) == 5 and min(c.values()) >= 100:
        full.append((d.name, len(fs)))
print("  5 场景齐全：%d 个" % len(full))
for n, k in sorted(full, key=lambda x: -x[1])[:12]:
    print("   %-24s %5d" % (n, k))

print("\n=== 记录里有没有 lean6 的多场景批次 ===")
hits = []
for p in sorted((ROOT / "plans").glob("*.md")):
    txt = p.read_text(encoding="utf-8", errors="replace")
    for ln in txt.splitlines():
        if "lean6" in ln and re.search(r"s[2-5]|场景", ln):
            hits.append((p.name, ln.strip()[:120]))
print("  命中 %d 行：" % len(hits))
for h in hits[:12]:
    print("   %s: %s" % h)
