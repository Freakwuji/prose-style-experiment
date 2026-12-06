# -*- coding: utf-8 -*-
"""`plans/410`：4 场景 × 2 题的题面敏感度表。零额外调用。

用法：python -X utf8 code/qa_q2_table.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402
import qa_p3_cvgate as G               # noqa: E402
from qa_compare import wilson          # noqa: E402

K1 = "，、；：,;:"
POOL = ROOT / "results" / "pool_n19"

# scene -> (旧题臂, 新题臂, head)
PAIRS = {
    1: ("a_p12_v2", "a_q2_s1_b", "v2"),
    2: ("a_p17_s2_base", "a_q2_s2_b", "v1"),
    3: ("a_p18_s3_base", "a_q2_s3_b", "v1"),
    4: ("a_p13_s4_base", "a_q2_s4_b", "v1"),
}


def load(tag: str, scene: int):
    d = POOL / tag
    rows = []
    for f in sorted(d.glob("s%dc*.md" % scene)):
        t = f.read_text(encoding="utf-8-sig")
        ft = BS.feat(t)
        rows.append({"ecv": G.edge_cv(t, K1), "len": ft["len"], "C3": ft["C3"]})
    return rows


def rates(rs):
    lo = sum(1 for r in rs if 600 <= r["len"] <= 900)
    cl = sum(1 for r in rs if 600 <= r["len"] <= 900 and r["C3"] == 0)
    return lo, cl, len(rs), wilson(lo, len(rs)), wilson(cl, len(rs))


def main() -> int:
    print("场景  head   旧题(n)  旧干净稿        新题(n)  新干净稿        差(pp)   edge_cv 旧/新    Δ")
    tab = {}
    for s, (old, new, head) in PAIRS.items():
        ro, rn = load(old, s), load(new, s)
        lo_o, cl_o, n_o, w_lo_o, w_cl_o = rates(ro)
        lo_n, cl_n, n_n, w_lo_n, w_cl_n = rates(rn)
        eo = st.median([r["ecv"] for r in ro])
        en = st.median([r["ecv"] for r in rn])
        diff = 100.0 * (cl_n / n_n - cl_o / n_o)
        tab[s] = dict(cl_o=cl_o / n_o, cl_n=cl_n / n_n, n_o=n_o, n_n=n_n,
                      ci_o=w_cl_o, ci_n=w_cl_n, eo=eo, en=en, head=head)
        print("s%d     %s  %-9s %.1f%%[%.2f,%.2f]  %-9s %.1f%%[%.2f,%.2f]  %+6.1f  %.3f/%.3f  %+.3f"
              % (s, head, "%s(%d)" % (old[-8:], n_o), 100 * cl_o / n_o, w_cl_o[0], w_cl_o[1],
                 "%s(%d)" % (new[-8:], n_n), 100 * cl_n / n_n, w_cl_n[0], w_cl_n[1],
                 diff, eo, en, en - eo))

    diffs = [100.0 * (v["cl_n"] - v["cl_o"]) for v in tab.values()]
    print("\n题面效应（新−旧，pp）：" + " ／ ".join("s%d %+.1f" % (s, 100 * (v["cl_n"] - v["cl_o"])) for s, v in tab.items()))
    print("  极差 %.1fpp ／ 方向：%s" % (max(diffs) - min(diffs),
          "有正有负（方向不定）" if min(diffs) < 0 < max(diffs) else "同向"))
    j1 = min(diffs) < 0 < max(diffs)

    old_rank = sorted(tab, key=lambda s: -tab[s]["cl_o"])
    new_rank = sorted(tab, key=lambda s: -tab[s]["cl_n"])
    print("\n场景排序（干净稿高→低）")
    print("  旧题：%s" % " > ".join("s%d(%.1f%%)" % (s, 100 * tab[s]["cl_o"]) for s in old_rank))
    print("  新题：%s" % " > ".join("s%d(%.1f%%)" % (s, 100 * tab[s]["cl_n"]) for s in new_rank))
    j2 = old_rank == new_rank
    print("  ⇒ 排序%s ⇒ J2 %s" % ("一致" if j2 else "不一致", "成立" if j2 else "**未能证明**"))

    ecv = [abs(v["en"] - v["eo"]) for v in tab.values()]
    print("\nedge_cv 换题位移：%s ｜ 最大 %.3f ⇒ J3 %s"
          % (" ／ ".join("%.3f" % x for x in ecv), max(ecv), "成立" if max(ecv) < 0.06 else "**不成立**"))

    print("\n判据：J1 %s ｜ J2 %s ｜ J3 %s"
          % ("成立" if j1 else "未能证明", "成立" if j2 else "未能证明",
             "成立" if max(ecv) < 0.06 else "未能证明"))
    print("注：场景 1 的配对是 head v2，其余 v1 ⇒ 跨场景绝对率不可直接比，只比场景内差值与排序。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
