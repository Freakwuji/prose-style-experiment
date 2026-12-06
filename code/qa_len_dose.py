# -*- coding: utf-8 -*-
"""`plans/435`：长度剂量—反应表与弹性。零额外调用。

只读 results/pool_n19。剂量 = 题干里的「全文约 N 汉字」（默认 1200）。
用法：python -X utf8 code/qa_len_dose.py
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402

POOL = ROOT / "results" / "pool_n19"

# (剂量, 场景, 臂)
DOSES = [
    (600, 1, "a_lenA_600"), (600, 4, "a_lenA_600"),
    (1200, 1, "a_p12_v2"), (1200, 2, "a_p17_s2_base"),
    (1200, 3, "a_p18_s3_base"), (1200, 4, "a_p13_s4_base"),
    (1800, 1, "a_lenB_1800"), (1800, 2, "a_lenG_s2_1800"),
    (1800, 3, "a_lenH_s3_1800"), (1800, 4, "a_lenB_1800"),
]
SEPARATE = [(1800, 4, "a_lenJ_s4_sent45_1800")]   # 句数也改了 ⇒ 单列


def med(tag, scene):
    docs = [BS.feat(f.read_text(encoding="utf-8-sig"))
            for f in sorted((POOL / tag).glob("s%dc*.md" % scene))]
    if not docs:
        return None
    return st.median([d["len"] for d in docs]), len(docs)


def slope(pts):
    """ln(实现中位) 对 ln(剂量) 的最小二乘斜率。"""
    xs = [math.log(p[0]) for p in pts]
    ys = [math.log(p[1]) for p in pts]
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return float("nan")
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx


def main() -> int:
    table = {}
    print("%-6s %8s %-22s %4s %8s" % ("场景", "剂量", "臂", "n", "实现中位"))
    for dose, scene, tag in DOSES:
        r = med(tag, scene)
        if r is None:
            print("%-6s %8d %-22s 缺" % ("s%d" % scene, dose, tag))
            continue
        m, n = r
        table.setdefault(scene, {})[dose] = m
        print("%-6s %8d %-22s %4d %8.1f" % ("s%d" % scene, dose, tag, n, m))
    for dose, scene, tag in SEPARATE:
        r = med(tag, scene)
        if r:
            print("%-6s %8d %-22s %4d %8.1f  ← 句数也改，单列" % ("s%d" % scene, dose, tag, r[1], r[0]))

    print("\n—— 弹性 e = Δln(实现中位)/Δln(剂量) ——")
    elas = {}
    for scene in sorted(table):
        pts = sorted(table[scene].items())
        if len(pts) < 2:
            continue
        e = slope(pts)
        elas[scene] = e
        note = "" if len(pts) >= 3 else "（仅两点，参考）"
        print("  s%d：剂量 %s ⇒ 实现 %s，e = %.3f %s"
              % (scene, "→".join(str(d) for d, _ in pts),
                 "→".join("%.1f" % m for _, m in pts), e, note))

    if elas:
        vals = list(elas.values())
        print("\nJ1 无弹性（四场景 e 全 < 0.35）：%s（极差 %.3f）"
              % ("成立" if all(v < 0.35 for v in vals) else "**未成立**", max(vals) - min(vals)))
        top = max(max(d.values()) for d in table.values())
        print("J2 天花板（四场景实现中位最大 ≤ 750）：最大 %.1f ⇒ %s"
              % (top, "成立" if top <= 750 else "**未成立**"))
        print("J3 场景差异（e 极差 ≥ 0.15）：%.3f ⇒ %s"
              % (max(vals) - min(vals), "成立" if max(vals) - min(vals) >= 0.15 else "**未成立**"))

    print("\nJ4 要拿到 600–900 字，题干该写多少（线性插值，超出剂量范围标外推）：")
    for scene in sorted(table):
        pts = sorted(table[scene].items())
        if len(pts) < 2:
            continue
        (d1, m1), (d2, m2) = pts[0], pts[-1]
        if m2 == m1:
            print("  s%d：实现几乎不随剂量变（%.1f→%.1f）⇒ **无可用推荐值**" % (scene, m1, m2))
            continue
        for target in (700, 800):
            d = d1 + (target - m1) * (d2 - d1) / (m2 - m1)
            flag = "" if d1 <= d <= d2 else "  ← 外推"
            print("  s%d：目标 %d 字 ⇒ 题干约 %.0f 字%s" % (scene, target, d, flag))
    print("\n注：剂量点只有三个、且跨日跨批 ⇒ 弹性含批次漂移；两点斜率仅参考。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
