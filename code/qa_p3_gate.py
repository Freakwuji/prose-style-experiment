# -*- coding: utf-8 -*-
"""`edge_cv` 与成品率的关系（`plans/390`，零调用）。

口径：闸门用 `code/band_twoside.py` 的 `feat`（只读导入）；`edge_cv` 用 K1。

用法：python -X utf8 code/qa_p3_gate.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS         # noqa: E402
import qa_p3_cvgate as G          # noqa: E402

SEPS = "，、；：,;:"
HUMAN_FLOOR = 0.496


def mde2(a, b):
    n1, n2 = len(a), len(b)
    s1 = st.stdev(a) if n1 > 1 else 0.0
    s2 = st.stdev(b) if n2 > 1 else 0.0
    return 2.8 * (s1 * s1 / n1 + s2 * s2 / n2) ** 0.5


def main() -> int:
    rows = []
    for d in sorted((ROOT / "results" / "pool_n19").glob("a_*")):
        if not d.is_dir():
            continue
        fs = [f for f in sorted(d.glob("s*c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
        if len(fs) < 60:
            continue
        for f in fs[:200]:
            t = f.read_text(encoding="utf-8-sig")
            try:
                feat = BS.feat(t)
            except Exception:
                continue
            rows.append(dict(arm=d.name, len=feat["len"], C3=feat["C3"], O3c=feat["O3c"],
                             ecv=G.edge_cv(t, SEPS)))
    print("文档 %d，臂 %d" % (len(rows), len({r["arm"] for r in rows})))

    lenok = [r for r in rows if 600 <= r["len"] <= 900]
    clean = [r for r in lenok if r["C3"] == 0]
    strict = [r for r in clean if 39.13 <= r["O3c"] <= 78.26]
    print("长度门 %.1f%%（%d/%d）  干净稿 %.1f%%（%d/%d）  严格 %.1f%%（%d/%d）"
          % (100 * len(lenok) / len(rows), len(lenok), len(rows),
             100 * len(clean) / len(rows), len(clean), len(rows),
             100 * len(strict) / len(rows), len(strict), len(rows)))

    allv = [r["ecv"] for r in rows]
    print("\n全池 edge_cv：均 %.3f 中 %.3f SD %.3f min %.3f **max %.3f**"
          % (st.mean(allv), st.median(allv), st.stdev(allv), min(allv), max(allv)))
    print("人类最低语域线 %.3f" % HUMAN_FLOOR)

    for name, grp in (("长度门", lenok), ("干净稿", clean), ("严格", strict)):
        x = [r["ecv"] for r in grp]
        y = [r["ecv"] for r in rows if r not in grp]
        if not x or not y:
            continue
        dlt = st.median(x) - st.median(y)
        m = mde2(x, y)
        print("  %s 通过 n=%d 中位 %.3f ／ 未通过 n=%d 中位 %.3f ⇒ Δ=%+.3f MDE %.3f z=%.1f"
              % (name, len(x), st.median(x), len(y), st.median(y), dlt, m, abs(dlt) / m if m else 0))

    x = [r["ecv"] for r in strict]
    y = [r["ecv"] for r in rows if r not in strict]
    dlt, m = st.median(x) - st.median(y), mde2(x, y)
    print("\nJ1：Δ=%+.3f MDE %.3f ⇒ %s" % (dlt, m,
          "通过严格档的更高（同向）" if abs(dlt) > m and dlt > 0 else
          ("通过严格档的更低（反向）" if abs(dlt) > m else "未能证明有关联")))

    mx = max(allv)
    print("J2：全池 max %.3f vs 人类下沿 %.3f ⇒ %s" % (
        mx, HUMAN_FLOOR,
        "有文档够到人类最低语域" if mx >= HUMAN_FLOOR else "该轴在当前池不可达"))

    hit = [r for r in strict if r["ecv"] >= HUMAN_FLOOR]
    y2 = [r for r in rows if r["ecv"] >= HUMAN_FLOOR]
    print("J3：严格档 ∧ edge_cv≥%.3f ⇒ %d/%d = %.2f%%；全池命中 %d/%d = %.2f%%"
          % (HUMAN_FLOOR, len(hit), len(strict), 100 * len(hit) / max(len(strict), 1),
             len(y2), len(rows), 100 * len(y2) / len(rows)))
    print("  投影成品率（严格 ∧ 该轴）全池 %d/%d = %.2f%%"
          % (len(hit), len(rows), 100 * len(hit) / len(rows)))

    by_arm = {}
    for r in rows:
        a = by_arm.setdefault(r["arm"], [0, 0])
        a[1] += 1
        if r["ecv"] >= HUMAN_FLOOR:
            a[0] += 1
    top = sorted(by_arm.items(), key=lambda kv: -kv[1][0] / kv[1][1])[:8]
    print("\n命中率最高的臂：")
    for arm, (k, n) in top:
        print("  %-24s %3d/%3d = %5.1f%%" % (arm, k, n, 100 * k / n))
    print("命中文档的 len 中位 %.0f（全池 %.0f）；命中且严格 %d 篇"
          % (st.median([r["len"] for r in y2]), st.median([r["len"] for r in rows]), len(hit)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
