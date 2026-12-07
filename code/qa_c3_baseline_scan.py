# -*- coding: utf-8 -*-
"""零成本：把「骨架 `conn1g` 的 `C3` 效应 vs 题面基线 `C3`」的四点扩成更多点。

对每个场景，打印所有臂的（中位, `C3`），供人工配对"基线臂（无骨架/state）"与"`conn1g` 臂"。
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402


def stat(d, sc):
    files = sorted(d.glob("s%dc*.md" % sc))
    if not files:
        return None
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    return (len(rows), st.median([r["len"] for r in rows]),
            sum(1 for r in rows if r["C3"] != 0) / len(rows))


def main() -> int:
    base = ROOT / "results" / "pool_n19"
    keys = ("conn1g", "state", "_base", "null", "_c", "_b", "plain")
    for sc in (1, 2, 3):
        print("\n===== s%d：含 conn1g / state / base 的臂 =====" % sc)
        rows = []
        for d in sorted(base.iterdir()):
            if not d.is_dir():
                continue
            if ("s%d" % sc) not in d.name:
                continue
            if d.name.startswith(("bc_", "r6", "r4", "v4", "zero", "zfirst", "s%d_" % sc)):
                continue
            if not any(k in d.name for k in keys):
                continue
            r = stat(d, sc)
            if r:
                rows.append((d.name, r))
        for name, (n, med, c3) in rows:
            print("%-30s n=%3d 中位 %6.1f  C3 %5.1f%%" % (name, n, med, 100 * c3))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
