# -*- coding: utf-8 -*-
"""`plans/409` 读数：场景 4 的新旧两道题对比（同骨架/配方/head）。零额外调用。

用法：python -X utf8 code/qa_s4_compare.py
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
NEW = ROOT / "results" / "pool_n19" / "a_q2_s4_b"
OLD = ROOT / "results" / "pool_n19" / "a_p13_s4_base"


def load(d: Path):
    rows = []
    for f in sorted(d.glob("s4c*.md")):
        t = f.read_text(encoding="utf-8-sig")
        ft = BS.feat(t)
        rows.append({"ecv": G.edge_cv(t, K1), "len": ft["len"], "C3": ft["C3"]})
    return rows


def mde(a, b):
    return 2.8 * ((st.stdev(a) ** 2 / len(a)) + (st.stdev(b) ** 2 / len(b))) ** 0.5


def main() -> int:
    nw, od = load(NEW), load(OLD)
    out = {}
    for tag, rs in (("新题 a_q2_s4_b", nw), ("旧题 a_p13_s4_base", od)):
        e = [r["ecv"] for r in rs]
        ln = [r["len"] for r in rs]
        lo = sum(1 for x in ln if 600 <= x <= 900)
        cl = sum(1 for r in rs if 600 <= r["len"] <= 900 and r["C3"] == 0)
        w1, w2 = wilson(lo, len(rs)), wilson(cl, len(rs))
        out[tag] = (lo, cl, len(rs), w1, w2)
        print("%-18s n=%3d edge_cv 均%.3f 中%.3f ｜ len 中%.0f 均%.0f" %
              (tag, len(rs), st.mean(e), st.median(e), st.median(ln), st.mean(ln)))
        print("     长度门 %d/%d=%.1f%% CI[%.3f,%.3f] ｜ 干净稿 %d/%d=%.1f%% CI[%.3f,%.3f]" %
              (lo, len(rs), 100.0 * lo / len(rs), w1[0], w1[1],
               cl, len(rs), 100.0 * cl / len(rs), w2[0], w2[1]))

    a = [r["ecv"] for r in nw]
    b = [r["ecv"] for r in od]
    d = st.mean(a) - st.mean(b)
    print("\nedge_cv：Δ均=%+.3f MDE=%.3f z=%.2f ｜ 对称 AUC %.3f"
          % (d, mde(a, b), abs(d) / mde(a, b), G.sym_auc_ci(b, a)[0]))

    _, cl_n, n_n, _, w_n = out["新题 a_q2_s4_b"]
    _, cl_o, n_o, _, w_o = out["旧题 a_p13_s4_base"]
    sep = (w_n[1] < w_o[0]) or (w_o[1] < w_n[0])
    print("\n判据（干净稿 %d/%d=%.1f%% vs %d/%d=%.1f%%）" % (cl_n, n_n, 100.0 * cl_n / n_n, cl_o, n_o, 100.0 * cl_o / n_o))
    print("  Wilson CI %s重叠 ⇒ %s" % ("不" if sep else "",
          "**J2 成立：换掉这道题干净稿显著升高 ⇒ 「场景 4 更难写」撤回**" if sep and cl_n / n_n > cl_o / n_o
          else ("J1 成立：新题不高于旧题 ⇒ 场景 4 的难度站得住" if cl_n / n_n <= cl_o / n_o
                else "两可：点估计更高但 CI 重叠 ⇒ 未能证明")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
