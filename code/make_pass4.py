# -*- coding: utf-8 -*-
"""抽 120 份 s4 稿（已修 3 遍）做第 4 遍修复，测边际收益。"""
import random
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

src = ROOT / "results" / "pool_n19" / "bc_sent62s4"
od = ROOT / "results" / "pool_n19" / "pass4_in"
od.mkdir(parents=True, exist_ok=True)
for f in od.glob("*.md"):
    f.unlink()

files = sorted(src.glob("s*c*.md"))
random.Random(20261204).shuffle(files)
for p in files[:120]:
    shutil.copyfile(p, od / p.name)
print("抽出 %d 份（已修 3 遍）→ %s" % (min(120, len(files)), od))
