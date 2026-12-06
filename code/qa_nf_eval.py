# -*- coding: utf-8 -*-
"""`plans/404` 读数：机器同语域（技术解答体）vs 人类教科书 vs 机器小说。零额外调用。

用法：python -X utf8 code/qa_nf_eval.py
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import qa_p3_cvgate as G           # noqa: E402
from qa_p3_webnovel import read_any, windows as nw   # noqa: E402

SEPS = "，、；：,;:"
NF = ROOT / "results" / "pool_n19" / "a_nf_textbook"
TB = Path(r"D:\My World\Study\Program Practise\学习\资料底本\计算机网络\习题\释疑与习题解答_第8版_全文.txt")
FLOOR = 0.496


def mde(a, b):
    s1, s2 = st.stdev(a), st.stdev(b)
    return 2.8 * ((s1 * s1 / len(a)) + (s2 * s2 / len(b))) ** 0.5


def main() -> int:
    nf_t = [f.read_text(encoding="utf-8-sig") for f in sorted(NF.glob("nf*.md"))]
    print("机器非小说 %d 份" % len(nf_t))
    nf = [(G.edge_cv(t, SEPS), BS.feat(t)["len"], BS.feat(t)["C3"], BS.feat(t)["O3c"]) for t in nf_t]
    e_nf = [x[0] for x in nf]
    print("  edge_cv 均 %.3f 中位 %.3f SD %.3f min %.3f max %.3f"
          % (st.mean(e_nf), st.median(e_nf), st.stdev(e_nf), min(e_nf), max(e_nf)))
    print("  长度 均 %.0f 中位 %.0f ｜ C3 均 %.2f ｜ O3c 均 %.1f"
          % (st.mean([x[1] for x in nf]), st.median([x[1] for x in nf]),
             st.mean([x[2] for x in nf]), st.mean([x[3] for x in nf])))

    tb = [G.edge_cv(w, SEPS) for w in nw(read_any(TB), 60)]
    print("人类教科书 %d 窗：均 %.3f 中位 %.3f" % (len(tb), st.mean(tb), st.median(tb)))

    rows = json.loads((ROOT / "results" / "qa_p3_docs.json").read_text(encoding="utf-8"))["rows"]
    m12 = [r for r in rows if r["arm"] == "a_p12_v2"]
    e_m = [r["ecv"] for r in m12]
    print("机器小说 %d 篇：均 %.3f 中位 %.3f" % (len(e_m), st.mean(e_m), st.median(e_m)))

    print("\n=== 对比（都报 Δ 与 MDE）===")
    for name, other, lab in (("人类教科书", tb, "教科"), ("机器小说", e_m, "小说")):
        d = st.mean(e_nf) - st.mean(other)
        print("机器非小说 vs %-5s Δ均=%+.3f MDE=%.3f z=%.2f ｜ 对称 AUC %.3f"
              % (name, d, mde(e_nf, other), abs(d) / mde(e_nf, other),
                 G.sym_auc_ci(other, e_nf)[0]))

    med = st.median(e_nf)
    print("\n判据：机器非小说中位 %.3f（门槛：J1 ≥0.496 ｜ J2 0.44–0.496 ｜ J3 <0.44）" % med)
    if med >= FLOOR:
        v = "J1 成立：差距主要是**语域**，400 §2.3 须收窄"
    elif med >= 0.44:
        v = "J2：语域能抬一截但抬不到人类带 ⇒ 部分语域效应"
    else:
        v = "J3 成立：换语域也抬不起来 ⇒ 「机器低」跨语域成立"
    print("  ⇒ " + v)
    print("  人类带内比例：%d/%d = %.1f%%（人类教科书 %d/%d 在带内）"
          % (sum(1 for x in e_nf if x >= FLOOR), len(e_nf), 100.0 * sum(1 for x in e_nf if x >= FLOOR) / len(e_nf),
             sum(1 for x in tb if x >= FLOOR), len(tb)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
