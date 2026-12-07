# -*- coding: utf-8 -*-
"""`plans/502`：`A91` 的全臂复核——干净稿率 vs 该臂自己的中位长度（零成本）。

`A91` 预测：中位 <600 时干净稿必降，中位 ≥700 时才升。
本脚本把全部既存臂按中位分箱，看干净稿率随中位的形状。
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import band_twoside as BS      # noqa: E402

LO, HI = 39.13, 78.26
POOL = ROOT / "results" / "pool_n19"


def arm_stats(d: Path):
    files = sorted(d.glob("s*c*.md"))
    if len(files) < 30:
        return None
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    n = len(rows)
    lens = [x["len"] for x in rows]
    clean = [x for x in rows if 600 <= x["len"] <= 900 and x["C3"] == 0]
    strict = [x for x in clean if LO <= x["O3c"] <= HI]
    return dict(
        tag=d.name, n=n, med=st.median(lens),
        short=sum(1 for x in rows if x["len"] < 600) / n,
        clean=len(clean) / n,
        strict=len(strict) / n,
        inner=(len(strict) / len(clean)) if clean else 0.0,
    )


arms = [a for a in (arm_stats(d) for d in sorted(POOL.glob("a_*")) if d.is_dir()) if a]
arms.sort(key=lambda a: a["med"])

print("共 %d 个臂（n≥30）" % len(arms))
print("%-30s %5s %7s %7s %7s %7s %7s" % ("tag", "n", "中位", "偏短", "干净稿", "严格率", "内带"))
for a in arms:
    print("%-30s %5d %7.1f %6.1f%% %6.1f%% %6.1f%% %6.1f%%"
          % (a["tag"], a["n"], a["med"], 100 * a["short"], 100 * a["clean"],
             100 * a["strict"], 100 * a["inner"]))

BINS = [(0, 500), (500, 600), (600, 650), (650, 700), (700, 750), (750, 800), (800, 10**9)]
print()
print("== 按中位分箱（每箱给臂数、干净稿率中位、内带率中位）==")
for lo, hi in BINS:
    sel = [a for a in arms if lo <= a["med"] < hi]
    if not sel:
        continue
    print("  [%4d,%4s)  臂数 %2d   干净稿中位 %5.1f%%   内带中位 %5.1f%%   严格率中位 %5.1f%%"
          % (lo, hi if hi < 10**9 else "∞", len(sel),
             100 * st.median([a["clean"] for a in sel]),
             100 * st.median([a["inner"] for a in sel]),
             100 * st.median([a["strict"] for a in sel])))

# 相关性：中位 vs 干净稿
xs = [a["med"] for a in arms]
ys = [a["clean"] for a in arms]
mx, my = st.mean(xs), st.mean(ys)
cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / len(xs)
r = cov / (st.pstdev(xs) * st.pstdev(ys)) if st.pstdev(xs) and st.pstdev(ys) else float("nan")
print()
print("中位 vs 干净稿率的 Pearson r = %+.3f（n=%d 臂，非独立样本，仅作描述）" % (r, len(arms)))
