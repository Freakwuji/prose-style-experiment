# -*- coding: utf-8 -*-
"""`plans/406`：公式/数字是否在"替我们切分句"。零额外调用。

用法：python -X utf8 code/qa_nf_formula.py
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K                   # noqa: E402
import qa_p3_cvgate as G               # noqa: E402
from qa_p3_webnovel import read_any, windows as nw   # noqa: E402

CN = "，、；："
KEEP_PUNCT = "，。！？；：、…—"
NF = ROOT / "results" / "pool_n19" / "a_nf_textbook"
TB = Path(r"D:\My World\Study\Program Practise\学习\资料底本\计算机网络\习题\释疑与习题解答_第8版_全文.txt")
NUM = re.compile(r"[A-Za-z0-9][A-Za-z0-9\.\-/%×*+=^()]*")


def strip_ascii(t: str) -> str:
    return "".join(ch for ch in t if K.hz(ch) or ch in KEEP_PUNCT)


def mask_num(t: str) -> str:
    return NUM.sub("某", t)


def dens(t: str) -> float:
    hz = len(K.hz(t)) or 1
    other = sum(1 for ch in t if not K.hz(ch) and ch not in KEEP_PUNCT and not ch.isspace())
    return 1000.0 * other / hz


def mde(a, b):
    return 2.8 * ((st.stdev(a) ** 2 / len(a)) + (st.stdev(b) ** 2 / len(b))) ** 0.5


def pear(x, y):
    mx, my = st.mean(x), st.mean(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    den = (sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y)) ** 0.5
    return num / den if den else 0.0


def main() -> int:
    nf_t = [f.read_text(encoding="utf-8-sig") for f in sorted(NF.glob("nf*.md"))]
    tb_t = nw(read_any(TB), 60)
    print("机器 %d 份 ／ 人类教科书 %d 窗" % (len(nf_t), len(tb_t)))

    rows = []
    for tag, fn in (("原始", lambda t: t), ("剥离", strip_ascii), ("数字化", mask_num)):
        a = [G.edge_cv(fn(t), CN) for t in nf_t]
        b = [G.edge_cv(fn(t), CN) for t in tb_t]
        d = st.mean(a) - st.mean(b)
        m = mde(a, b)
        rows.append((tag, a, b, d, m))
        print("\n[%s] 机器 均%.3f 中%.3f ｜ 人类 均%.3f 中%.3f ⇒ Δ=%+.3f MDE=%.3f z=%.2f 对称AUC %.3f"
              % (tag, st.mean(a), st.median(a), st.mean(b), st.median(b), d, m, abs(d) / m,
                 G.sym_auc_ci(b, a)[0]))

    dr_nf = [dens(t) for t in nf_t]
    dr_tb = [dens(t) for t in tb_t]
    print("\nASCII 密度（每千汉字）机器 中%.1f ｜人类 中%.1f" % (st.median(dr_nf), st.median(dr_tb)))
    r = pear(dr_nf, rows[0][1])
    print("J3：机器组内 密度~edge_cv r=%.3f ⇒ %s" % (r, "密度驱动" if r > 0.4 else "无强密度驱动"))

    keep = True
    for tag, a, b, d, m in rows[1:]:
        if st.median(a) < 0.496 and st.median(b) >= 0.55:
            print("%s版落入 J1 形态（机器中位 %.3f <0.496 且人类 %.3f ≥0.55）⇒ **收窄**"
                  % (tag, st.median(a), st.median(b)))
            keep = False
        elif st.median(a) >= 0.55 and abs(d) <= m:
            print("%s版满足 J2（机器中位 %.3f ≥0.55，Δ 在 MDE 内）" % (tag, st.median(a)))
        else:
            print("%s版既非 J1 也非 J2（机器中位 %.3f，Δ=%+.3f MDE=%.3f）" % (tag, st.median(a), d, m))
    print("\n⇒ %s" % ("404 结论在纯汉字串口径下稳健通过" if keep else "404 结论须再收窄"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
