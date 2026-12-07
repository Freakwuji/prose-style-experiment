# -*- coding: utf-8 -*-
"""`plans/496`：批间漂移审计——同一 tag 的前后半批差多少？（零成本）"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import band_twoside as BS      # noqa: E402

LO, HI = 39.13, 78.26
POOL = ROOT / "results" / "pool_n19"


def num(f: Path) -> int:
    m = re.search(r"c(\d+)", f.name)
    return int(m.group(1)) if m else 0


def stat(files):
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    n = len(rows)
    if not n:
        return None
    clean = [x for x in rows if 600 <= x["len"] <= 900 and x["C3"] == 0]
    strict = [x for x in clean if LO <= x["O3c"] <= HI]
    return dict(n=n, med=st.median([x["len"] for x in rows]),
                clean=len(clean) / n, strict=len(strict) / n,
                inner=(len(strict) / len(clean)) if clean else 0.0)


rows = []
for d in sorted(POOL.glob("a_*")):
    if not d.is_dir():
        continue
    for sc in ("s1", "s2", "s3", "s4"):
        fs = sorted(d.glob("%sc*.md" % sc), key=num)
        if len(fs) < 240:
            continue
        h = len(fs) // 2
        A, B = stat(fs[:h]), stat(fs[h:])
        if not A or not B:
            continue
        rows.append((d.name, sc, len(fs), A, B))

print("%-26s %-3s %4s  %7s %7s %7s | %7s %7s %7s | %s"
      % ("tag", "sc", "n", "严A", "严B", "差", "净A", "净B", "净差", "内带差"))
worst = []
for tag, sc, n, A, B in rows:
    ds = abs(B["strict"] - A["strict"])
    dc = abs(B["clean"] - A["clean"])
    di = abs(B["inner"] - A["inner"])
    print("%-26s %-3s %4d  %6.1f%% %6.1f%% %+6.1f | %6.1f%% %6.1f%% %+6.1f | %+6.1f"
          % (tag, sc, n, 100 * A["strict"], 100 * B["strict"], 100 * (B["strict"] - A["strict"]),
             100 * A["clean"], 100 * B["clean"], 100 * (B["clean"] - A["clean"]),
             100 * (B["inner"] - A["inner"])))
    worst.append((ds, dc, di, tag, sc, n))

if worst:
    print()
    print("== 汇总（%d 个臂）==" % len(worst))
    for k, name in ((0, "严格率"), (1, "干净稿"), (2, "内带率")):
        v = [w[k] for w in worst]
        print("  %s 半批绝对差：中位 %.1fpp，最大 %.1fpp（%s）"
              % (name, 100 * st.median(v), 100 * max(v),
                 max(worst, key=lambda w: w[k])[3]))
    # 二项抽样下限：n=120 时严格率差的标准误
    print("  参考：若只有抽样噪声，n=120/半批、p≈0.2 时 |差| 的中位期望 ≈ %.1fpp"
          % (100 * 0.6745 * (2 * 0.2 * 0.8 / 120) ** 0.5 * 2 ** 0.5))
