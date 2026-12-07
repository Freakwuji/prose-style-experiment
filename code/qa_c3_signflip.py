# -*- coding: utf-8 -*-
"""`plans/479`：六个配对点的 `ΔC3` 与"变号点"复算（R12：MDE 由脚本打印）。"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

# (标签, 场景, 基线 tag, 基线剂量, conn1g tag, conn1g 剂量, 同剂量?)
PAIRS = [
    ("s4 原题", 4, "a_p13_s4_base", 1200, "a_sk_conn1g_s4_1200", 1200, True),
    ("s3 題四", 3, "a_q4_s3_c", 1200, "a_q4_s3_cg", 1200, True),
    ("s3 題四", 3, "a_q4_s3_c18", 1800, "a_q4_s3_cg18", 1800, True),
    ("s3 第三题", 3, "a_q5_s3_c12", 1200, "a_q5_s3_cg36", 3600, False),
    ("s4 第三题", 4, "a_q3_s4_c", 1200, "a_q5_s4_cg24", 2400, False),
]


def c3(tag, sc):
    d = ROOT / "results" / "pool_n19" / tag
    files = sorted(d.glob("s%dc*.md" % sc))
    if not files:
        return None, 0
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    return sum(1 for r in rows if r["C3"] != 0) / len(rows), len(rows)


def main() -> int:
    print("%-10s %6s %8s %8s %10s %8s %8s %5s %8s" %
          ("配对", "剂量", "基线C3", "conn1g", "ΔC3", "MDE", "z", "同剂量", "n"))
    pts = []
    for label, sc, ta, da, tb, db, same in PAIRS:
        a, na = c3(ta, sc)
        b, nb = c3(tb, sc)
        if a is None or b is None:
            print("%-10s %6d  （缺臂：%s / %s）" % (label, da, ta if a is None else "", tb if b is None else ""))
            continue
        mde = 2.8 * math.sqrt(a * (1 - a) / na + b * (1 - b) / nb)
        d = b - a
        pts.append((a, d, label, da, db, same))
        print("%-10s %4d/%-4d %7.1f%% %7.1f%% %+9.1fpp %7.1fpp %+8.2f %5s %3d/%d" %
              (label, da, db, 100 * a, 100 * b, 100 * d, 100 * mde, d / mde if mde else 0,
               "是" if same else "否", na, nb))

    if len(pts) >= 2:
        print("\n—— 变号点（区间夹逼）——")
        hi = [p for p in pts if p[1] < 0]
        lo = [p for p in pts if p[1] > 0]
        print("削减（Δ<0）的基线：%s" % ", ".join("%.1f%%" % (100 * p[0]) for p in sorted(hi)))
        print("抬高（Δ>0）的基线：%s" % ", ".join("%.1f%%" % (100 * p[0]) for p in sorted(lo)))
        if hi and lo:
            print("⇒ 变号点夹在 %.1f%% 与 %.1f%% 之间"
                  % (100 * max(p[0] for p in lo), 100 * min(p[0] for p in hi)))
        k = len(pts)
        hit = sum(1 for p in pts if (p[1] < 0) == (p[0] >= 0.40))
        p_bin = 2 * (0.5 ** k)
        print("方向一致：%d/%d（按基线 ≥40%% 判削减）；二项 p ≈ %.4f" % (hit, k, p_bin))

    (ROOT / "results" / "qa_c3_signflip.json").write_text(
        json.dumps({"pairs": [{"label": p[2], "base_c3": p[0], "delta": p[1],
                               "dose_base": p[3], "dose_conn1g": p[4], "same_dose": p[5]}
                              for p in pts]}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_c3_signflip.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
