# -*- coding: utf-8 -*-
"""`plans/405`：`404` 的"语域解释"是真是分隔符/长度伪影。零额外调用。

用法：python -X utf8 code/qa_nf_check.py
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS                    # noqa: E402
import cohesion as K                          # noqa: E402
import qa_p3_cvgate as G                      # noqa: E402
from qa_p3_webnovel import read_any, windows as nw   # noqa: E402

K1 = "，、；：,;:"
CN = "，、；："
NF = ROOT / "results" / "pool_n19" / "a_nf_textbook"
TB = Path(r"D:\My World\Study\Program Practise\学习\资料底本\计算机网络\习题\释疑与习题解答_第8版_全文.txt")
FLOOR = 0.496
ASCII = re.compile(r"[,;:/]")


def head400(t: str) -> str:
    """取前 400 个汉字（保留标点）。"""
    n = 0
    for i, ch in enumerate(t):
        if K.hz(ch):
            n += 1
            if n == 400:
                return t[:i + 1]
    return t


def mde(a, b):
    return 2.8 * ((st.stdev(a) ** 2 / len(a)) + (st.stdev(b) ** 2 / len(b))) ** 0.5


def rate(t: str) -> float:
    hz = len(K.hz(t)) or 1
    return 1000.0 * len(ASCII.findall(t)) / hz


def main() -> int:
    nf_t = [f.read_text(encoding="utf-8-sig") for f in sorted(NF.glob("nf*.md"))]
    tb_raw = read_any(TB)
    tb_w = nw(tb_raw, 60)

    print("=== 口径 A：SEPS 含 ASCII（=404 用的 K1）===")
    a_nf = [G.edge_cv(t, K1) for t in nf_t]
    a_tb = [G.edge_cv(w, K1) for w in tb_w]
    print("  机器非小说 中位 %.3f ｜ 人类教科书 中位 %.3f" % (st.median(a_nf), st.median(a_tb)))

    print("=== 口径 B：SEPS 只含中文标点（去 ASCII）===")
    b_nf = [G.edge_cv(t, CN) for t in nf_t]
    b_tb = [G.edge_cv(w, CN) for w in tb_w]
    print("  机器非小说 均 %.3f 中位 %.3f SD %.3f ｜ 人类教科书 均 %.3f 中位 %.3f"
          % (st.mean(b_nf), st.median(b_nf), st.stdev(b_nf), st.mean(b_tb), st.median(b_tb)))
    d = st.mean(b_nf) - st.mean(b_tb)
    print("  Δ均=%+.3f MDE=%.3f z=%.2f ｜ 对称 AUC %.3f"
          % (d, mde(b_nf, b_tb), abs(d) / mde(b_nf, b_tb), G.sym_auc_ci(b_tb, b_nf)[0]))

    print("=== 检验 B：400 字同长比较（口径 B）===")
    h_nf = [G.edge_cv(head400(t), CN) for t in nf_t]
    h_tb = [G.edge_cv(head400(w), CN) for w in tb_w]
    d2 = st.mean(h_nf) - st.mean(h_tb)
    print("  机器 400 字 中位 %.3f ｜ 人类 400 字 中位 %.3f ｜ Δ均=%+.3f MDE=%.3f z=%.2f"
          % (st.median(h_nf), st.median(h_tb), d2, mde(h_nf, h_tb), abs(d2) / mde(h_nf, h_tb)))

    print("=== 检验 C：ASCII 标点密度（每千汉字）===")
    print("  机器非小说 %.1f ｜ 人类教科书窗口 %.1f ｜ 倍数 %.2f"
          % (st.median([rate(t) for t in nf_t]), st.median([rate(w) for w in tb_w]),
             st.median([rate(t) for t in nf_t]) / max(st.median([rate(w) for w in tb_w]), 1e-9)))

    print("\n=== 判据 ===")
    j1 = st.median(b_nf) < FLOOR and st.median(b_tb) >= 0.55
    j2 = abs(d2) > mde(h_nf, h_tb) and d2 < 0
    ratio = st.median([rate(t) for t in nf_t]) / max(st.median([rate(w) for w in tb_w]), 1e-9)
    print("J1（分隔符伪影）%s：去 ASCII 后机器中位 %.3f（门槛 <0.496 且教科书 ≥0.55）"
          % ("**触发**" if j1 else "未触发", st.median(b_nf)))
    print("J2（长度伪影）%s：同长 Δ=%+.3f，MDE=%.3f" % ("**触发**" if j2 else "未触发", d2, mde(h_nf, h_tb)))
    print("J3（公式密度）ASCII 率倍数 %.2f ⇒ %s" % (ratio,
          "支持伪影解释" if ratio >= 2 else "不支持伪影解释"))
    keep = (not j1) and (not j2) and ratio < 2
    print("\n⇒ %s" % ("404 结论保留" if keep else "**404 的「语域解释成立」撤回**"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
