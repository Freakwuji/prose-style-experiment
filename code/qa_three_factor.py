# -*- coding: utf-8 -*-
"""`plans/529`：**0 成本**检验三因子乘积公式

  严格率  =  长度门率  ×  (1 − `C3` 非零率)  ×  内带率

其中内带率 = 严格率 / 干净稿率（按定义）。所以公式成立**当且仅当**
"长度门"与"`C3==0`"两个条件近似独立（干净稿 ≈ 长度门 × (1−`C3`)）。
本脚本对全部 n≥100 的臂算：实测严格率 vs 公式预测严格率，给出偏差分布。

用法：
  python -X utf8 code/qa_three_factor.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import band_twoside as BS      # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26


def main() -> int:
    rows = []
    for d in sorted(POOL.glob("a_*")):
        fs = sorted(d.glob("s*c*.md"))
        if len(fs) < 100:
            continue
        n = gate = c3ok = clean = strict = 0
        for f in fs:
            try:
                x = BS.feat(f.read_text(encoding="utf-8-sig"))
            except Exception:                       # noqa: BLE001
                continue
            n += 1
            g = 600 <= x["len"] <= 900
            c = x["C3"] == 0
            gate += g
            c3ok += c
            cl = g and c
            clean += cl
            strict += cl and LO <= x["O3c"] <= HI
        if not n:
            continue
        gp, cp, clp, stp = gate / n, c3ok / n, clean / n, strict / n
        pred = gp * cp * (stp / clp if clp else 0.0)
        rows.append((d.name, n, 100 * gp, 100 * cp, 100 * clp, 100 * stp, 100 * pred,
                     100 * (stp - pred)))
    rows.sort(key=lambda r: -r[5])
    print("%-26s %4s %7s %7s %7s %7s %7s %7s" %
          ("臂", "n", "长度门", "1-C3", "干净稿", "严格率", "公式", "偏差"))
    for r in rows:
        print("%-26s %4d %7.1f %7.1f %7.1f %7.1f %7.1f %+7.2f"
              % (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7]))
    dev = [abs(r[7]) for r in rows]
    print()
    print("臂数 %d   |偏差| 中位 %.2fpp  最大 %.2fpp   超 2pp 的臂数 %d"
          % (len(rows), st.median(dev), max(dev), sum(1 for x in dev if x > 2)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
