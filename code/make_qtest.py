# -*- coding: utf-8 -*-
"""抽出 Bc 最高的 N 份稿子，供 repair_bc2 的引号回归测试用。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D   # noqa: E402
from defect_axes import hz   # noqa: E402

src = ROOT / "results" / "pool_n19" / "r60e"
od = ROOT / "results" / "pool_n19" / "qtest_in"
od.mkdir(parents=True, exist_ok=True)
for f in od.glob("*.md"):
    f.unlink()

rows = []
for p in sorted(src.glob("s*c*.md")):
    t = p.read_text(encoding="utf-8-sig")
    if len(hz(t)) < 600:
        continue
    rows.append((D.rates(t)["Bc"], p, t))
rows.sort(reverse=True)
for bc, p, t in rows[:10]:
    (od / p.name).write_text(t, encoding="utf-8")
    print(p.name, "Bc %.2f" % bc)
print("→ %s（10 份，引号应全配对）" % od)
