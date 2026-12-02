# -*- coding: utf-8 -*-
"""一次性探针：盘上现有语料能支撑哪些作者/多少 CJK 字（只读，输出极短）。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
CJK = re.compile(r"[\u4e00-\u9fa5]")


def cjk(s: str) -> int:
    return len(CJK.findall(s))


def read_any(p: Path) -> str:
    b = p.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", errors="replace")


man = ROOT / "data" / "corpora" / "hsr-books" / "_manifest.json"
print("== hsr-books manifest ==")
if man.exists():
    print(man.read_text(encoding="utf-8", errors="replace")[:800])

d = ROOT / "data" / "corpora" / "hsr-books"
files = sorted(d.glob("*.md")) if d.exists() else []
tot = sum(cjk(read_any(f)) for f in files)
print(f"\nhsr-books: {len(files)} md files, cjk={tot}")
if files:
    sample = sorted(files, key=lambda f: -f.stat().st_size)[:3]
    for f in sample:
        t = read_any(f)
        print(f"  {f.name} bytes={f.stat().st_size} cjk={cjk(t)}")
        print("   head:", t[:120].replace("\n", " "))

print("\n== 何夕 逐文件 ==")
hx = ROOT / "作品" / "何夕科幻小说合集（TXT）"
rows = []
for f in sorted(hx.rglob("*.txt")):
    t = read_any(f)
    rows.append((f.name, cjk(t), len(t)))
for name, c, n in rows:
    print(f"  {name:<26} cjk={c:>7} chars={n:>7}")
print(f"  合计 {len(rows)} 文件, cjk={sum(r[1] for r in rows)}")
