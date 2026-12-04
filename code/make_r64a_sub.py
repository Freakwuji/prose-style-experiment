# -*- coding: utf-8 -*-
"""从 r64a（1440 份）抽每场景 80 份做流水线子样本（WHU 路由吞吐只有官方 1/5，只能这样做）。"""
import random
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

src = ROOT / "results" / "pool_n19" / "r64a"
od = ROOT / "results" / "pool_n19" / "r64a_sub"
od.mkdir(parents=True, exist_ok=True)
for f in od.glob("*.md"):
    f.unlink()

rng = random.Random(20261204)
for sc in "235":
    files = sorted(src.glob("s%sc*.md" % sc))
    rng.shuffle(files)
    for p in files[:80]:
        shutil.copyfile(p, od / p.name)
print("子样本：%d 份 → %s" % (len(list(od.glob('*.md'))), od))
