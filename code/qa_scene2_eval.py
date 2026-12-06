# -*- coding: utf-8 -*-
"""`plans/408` 读数：新题干 vs 旧题干 vs 人类锚段。零额外调用。

用法：python -X utf8 code/qa_scene2_eval.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS            # noqa: E402
import qa_p3_cvgate as G             # noqa: E402
from qa_compare import wilson        # noqa: E402

K1 = "，、；：,;:"
NEW = ROOT / "results" / "pool_n19" / "a_q2_s1_b"
OLD = ROOT / "results" / "pool_n19" / "a_p12_v2"
FLOOR = 0.496
HUMAN = 0.561


def mde(a, b):
    return 2.8 * ((st.stdev(a) ** 2 / len(a)) + (st.stdev(b) ** 2 / len(b))) ** 0.5


def load(d: Path):
    rows = []
    for f in sorted(d.glob("s1c*.md")):
        t = f.read_text(encoding="utf-8-sig")
        ft = BS.feat(t)
        rows.append({"ecv": G.edge_cv(t, K1), "len": ft["len"], "C3": ft["C3"], "O3c": ft["O3c"]})
    return rows


def main() -> int:
    nw = load(NEW)
    od = load(OLD)
    for tag, rs in (("新题干 a_q2_s1_b", nw), ("旧题干 a_p12_v2", od)):
        e = [r["ecv"] for r in rs]
        ln = [r["len"] for r in rs]
        c3 = [r["C3"] for r in rs]
        print("%-18s n=%3d edge_cv 均%.3f 中%.3f SD%.3f ｜ len 中%.0f ｜ C3 均%.2f ｜ O3c 均%.1f"
              % (tag, len(rs), st.mean(e), st.median(e), st.stdev(e),
                 st.median(ln), st.mean(c3), st.mean(r["O3c"] for r in rs)))
        lo = sum(1 for x in ln if 600 <= x <= 900)
        cl = sum(1 for r in rs if 600 <= r["len"] <= 900 and r["C3"] == 0)
        w1 = wilson(lo, len(rs))
        w2 = wilson(cl, len(rs))
        print("     长度门 %d/%d=%.1f%% CI[%.3f,%.3f] ｜ 干净稿 %d/%d=%.1f%% CI[%.3f,%.3f]"
              % (lo, len(rs), 100.0 * lo / len(rs), w1[0], w1[1],
                 cl, len(rs), 100.0 * cl / len(rs), w2[0], w2[1]))

    a = [r["ecv"] for r in nw]
    b = [r["ecv"] for r in od]
    d = st.mean(a) - st.mean(b)
    print("\n新旧题干比较：Δ均=%+.3f MDE=%.3f z=%.2f ｜ 对称 AUC %.3f"
          % (d, mde(a, b), abs(d) / mde(a, b), G.sym_auc_ci(b, a)[0]))
    dn = st.mean(a) - HUMAN
    print("新题干 vs 人类锚段（0.561）：Δ=%+.3f MDE=%.3f z=%.2f ｜ 对称 AUC %.3f"
          % (dn, mde(a, [HUMAN] * 242), abs(dn) / mde(a, [HUMAN] * 242), 0.0))

    med = st.median(a)
    print("\n判据：新题干中位 %.3f（J1 <0.496 题面无关 ｜ J2 ≥0.496 题面依赖）" % med)
    print("  ⇒ " + ("J1 成立：人机分离不依赖这一道题" if med < FLOOR
                    else "J2 成立：**未能证明**题面无关，「每场景一题」升级为结论限制"))
    dmed = abs(st.median(a) - st.median(b))
    print("J3：|新中位 %.3f − 旧中位 %.3f| = %.3f，MDE(中位≈) %.3f ⇒ %s"
          % (st.median(a), st.median(b), dmed, 1.253 * st.stdev(a) / len(a) ** 0.5,
             "题干敏感（超出）" if dmed > 1.253 * st.stdev(a) / len(a) ** 0.5 else "在噪声内"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
