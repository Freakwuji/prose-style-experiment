# -*- coding: utf-8 -*-
"""`plans/411`：判据轴对题面的敏感度（4 组配对，零额外调用）。

用法：python -X utf8 code/qa_q2_axes.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402
from qa_report_pair import pair        # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = {
    1: ("a_p12_v2", "a_q2_s1_b", "v2"),
    2: ("a_p17_s2_base", "a_q2_s2_b", "v1"),
    3: ("a_p18_s3_base", "a_q2_s3_b", "v1"),
    4: ("a_p13_s4_base", "a_q2_s4_b", "v1"),
}
AXES = ["O3c", "S1", "C3", "C2", "Bc", "ci", "C", "len"]


def load(tag: str, scene: int):
    rows = []
    for f in sorted((POOL / tag).glob("s%dc*.md" % scene)):
        rows.append(BS.feat(f.read_text(encoding="utf-8-sig")))
    return rows


def mde_med(a, b):
    s1, s2 = st.stdev(a), st.stdev(b)
    return ((1.253 * s1 / len(a) ** 0.5) ** 2 + (1.253 * s2 / len(b) ** 0.5) ** 2) ** 0.5


def main() -> int:
    data = {}
    for s, (old, new, head) in PAIRS.items():
        ro, rn = load(old, s), load(new, s)
        print("s%d head=%s 旧 n=%d 新 n=%d" % (s, head, len(ro), len(rn)))
        data[s] = (ro, rn, head)

    print("\n轴     " + "  ".join("s%d Δ/MDE/z" % s for s in PAIRS) + "   越界数  方向")
    verdict = {}
    for ax in AXES:
        cells, over, signs = [], 0, []
        for s, (ro, rn, _h) in data.items():
            a = [r[ax] for r in ro]
            b = [r[ax] for r in rn]
            d = st.median(b) - st.median(a)
            m = mde_med(a, b)
            z = abs(d) / m if m else 0.0
            if abs(d) > m:
                over += 1
                signs.append(1 if d > 0 else -1)
            cells.append("%+7.2f/%5.2f/%4.1f" % (d, m, z))
        consistent = over >= 2 and abs(sum(signs)) == len(signs) and len(signs) >= 2
        if over == 0:
            v = "J1 可跨题引用"
        elif consistent:
            v = "J2 不可跨题引用（方向一致）"
        else:
            v = "J3 半敏感（%d 组越界，方向不定）" % over
        verdict[ax] = (over, v)
        print("%-6s %s   %d/4   %s" % (ax, " ".join(cells), over,
              "一致(%s)" % ("+" if sum(signs) > 0 else "-") if consistent else "不定"))

    print("\n=== 结论 ===")
    for ax, (over, v) in verdict.items():
        print("  %-4s %s" % (ax, v))

    print("\n=== 三个关键轴（R1：中位与均值同行给出；`qa_report_pair` 强制）===")
    for ax in ("S1", "O3c", "ci"):
        for s, (ro, rn, _h) in data.items():
            a = [r[ax] for r in ro]
            b = [r[ax] for r in rn]
            print("  " + pair("s%d %s 旧" % (s, ax), len(a), st.median(a), st.mean(a)))
            print("  " + pair("s%d %s 新" % (s, ax), len(b), st.median(b), st.mean(b)))
        dm = [st.mean([r[ax] for r in rn]) - st.mean([r[ax] for r in ro])
              for ro, rn, _h in data.values()]
        dmed = [st.median([r[ax] for r in rn]) - st.median([r[ax] for r in ro])
                for ro, rn, _h in data.values()]
        mism = [s for s, x, y in zip(list(data), dm, dmed) if (x > 0) != (y > 0) and x * y != 0]
        print("  ⇒ %s 均值差 %s ｜ 中位差 %s ｜ 逐场景符号不一致: %s\n"
              % (ax, " ".join("%+.2f" % x for x in dm), " ".join("%+.2f" % x for x in dmed),
                 ("s" + ",".join(str(m) for m in mism)) if mism else "无"))
    print("注：s1 的配对同时换了 head（v1→v2）⇒ 其 Δ 不能单独归因于题面。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
