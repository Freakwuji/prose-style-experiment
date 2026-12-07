# -*- coding: utf-8 -*-
"""零成本：为「每场景一题」缺口找 `state`@1200 基线臂（各场景各题面的标准对照）。"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

EDGE_LO, EDGE_HI = 39.13, 78.26


def stat(d, sc):
    files = sorted(d.glob("s%dc*.md" % sc))
    if not files:
        return None
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    n = len(rows)
    clean = [r for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return (n, st.median([r["len"] for r in rows]),
            sum(1 for r in rows if r["C3"] != 0) / n,
            len(clean) / n, len(strict) / n)


def main() -> int:
    base = ROOT / "results" / "pool_n19"
    for sc in (1, 2, 3, 4):
        print("\n===== s%d：候选基线臂（名字含 c12 / base / _c，n=120）=====" % sc)
        for d in sorted(base.iterdir()):
            if not d.is_dir() or ("s%d" % sc) not in d.name:
                continue
            nm = d.name
            if not any(k in nm for k in ("c12", "base", "_c")) or nm.startswith(("bc_", "v4", "r6", "r4", "zero", "zfirst")):
                continue
            r = stat(d, sc)
            if r and r[0] == 120:
                print("%-30s n=%3d 中位 %6.1f C3 %5.1f%% 干净稿 %5.1f%% 严格率 %5.1f%%"
                      % (nm, r[0], r[1], 100 * r[2], 100 * r[3], 100 * r[4]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
