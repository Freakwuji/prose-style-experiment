# -*- coding: utf-8 -*-
"""R110：事实覆盖率统计检验（零 API）——配额式轴规则是否显著降低事实遵从。

用法数：每篇命中 FACTS 的条数；Mann-Whitney U 检验 base vs quota、base vs une。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from scipy.stats import mannwhitneyu  # noqa: E402

OUT = ROOT / "results" / "samples_r109"
FACTS = ["老周", "小林", "阿列克谢", "木卫二", "3.2", "六边形", "0.8", "11分钟",
         "162", "2毫米", "海燕号", "氧气瓶", "激光测距仪", "1963"]


def hits(f: Path) -> int:
    t = re.sub(r"\s+", "", f.read_text(encoding="utf-8"))
    return sum(1 for k in FACTS if k in t)


def main():
    scores = {}
    for arm in ("base", "une", "quota"):
        scores[arm] = [hits(f) for f in sorted(OUT.glob(f"{arm}_*.md"))]
        print(f"  {arm:<6} {scores[arm]}  均值 {sum(scores[arm])/len(scores[arm]):.2f}")
    for a, b in (("base", "quota"), ("base", "une"), ("une", "quota")):
        u, p = mannwhitneyu(scores[a], scores[b], alternative="two-sided")
        print(f"  {a} vs {b}: U={u:.1f}, p={p:.4f}")


if __name__ == "__main__":
    main()
