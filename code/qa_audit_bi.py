# -*- coding: utf-8 -*-
"""`plans/399`：最后两类断言——方向无关重判（`381`）与分箱 AUC（`385`）。只读、零调用。

用法：python -X utf8 code/qa_audit_bi.py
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
import build_pool_specs as BPS     # noqa: E402
import cohesion as K               # noqa: E402
import qa_p3_cvgate as G           # noqa: E402

SEPS = "，、；：,;:"
TOL = 0.012
res = []


def chk(label, got, want, tol=TOL):
    ok = abs(got - want) <= tol
    res.append((ok, label))
    print("%s %-46s 实得 %s  期望 %.3f" % ("PASS" if ok else "**漂移**", label,
          ("%.4f" % got) if abs(got) < 5 else ("%.1f" % got), want))


def main() -> int:
    human = [BPS.clip(t, 680) for t in BPS.human_anchors(40)]
    hm = [(G.edge_cv(t, SEPS), BS.feat(t)["O3c"], BS.feat(t)["len"],
           K.rates(t)["n_sents"]) for t in human]

    rows = json.loads((ROOT / "results" / "qa_p3_docs.json").read_text(encoding="utf-8"))["rows"]
    m12 = [r for r in rows if r["arm"] == "a_p12_v2"]
    print("人类 %d ／ 机器 a_p12_v2 %d\n" % (len(hm), len(m12)))

    # 方向无关重判（381）
    a_ecv = G.sym_auc_ci([r["ecv"] for r in m12], [x[0] for x in hm])
    a_o3c = G.sym_auc_ci([r["O3c"] for r in m12], [x[1] for x in hm])
    chk("381 对称 AUC（edge_cv）", a_ecv[0], 0.983)
    chk("381 原始 AUC（edge_cv）", a_ecv[1], 0.016)
    chk("381 对称 AUC（O3c 基线）", a_o3c[0], 0.797)
    print("     S(edge_cv)=%.3f  S(O3c)=%.3f ⇒ %s"
          % (a_ecv[0] - 0.5, a_o3c[0] - 0.5,
             "edge_cv 强于所有原轴" if a_ecv[0] - 0.5 > a_o3c[0] - 0.5 else "未超过基线"))

    # 分箱 AUC（385）：按平均句长分三箱
    h_ms = [x[2] / max(x[3], 1) for x in hm]
    m_ms = [r["len"] / max(r["n_sents"], 1) for r in m12]
    allv = sorted(h_ms + m_ms)
    c1, c2 = allv[len(allv) // 3], allv[2 * len(allv) // 3]
    print("\n句均长三分位切点 %.2f / %.2f" % (c1, c2))

    def binof(v):
        return 0 if v <= c1 else (1 if v <= c2 else 2)

    print("     人类句均长 中位 %.2f ／ 机器 中位 %.2f" % (st.median(h_ms), st.median(m_ms)))
    parts = []
    for b in range(3):
        hb = [x[0] for x, ms in zip(hm, h_ms) if binof(ms) == b]
        mb = [r["ecv"] for r, ms in zip(m12, m_ms) if binof(ms) == b]
        if not hb or not mb:
            print("     箱%d：空" % (b + 1))
            continue
        a = G.sym_auc_ci(mb, hb)[0]
        print("     箱%d：人 %2d ／机 %3d  对称 AUC %.3f" % (b + 1, len(hb), len(mb), a))
        chk("385 箱%d 对称 AUC" % (b + 1), a, [0.997, 1.000, 0.993][b])
        parts.append((a, len(hb) * len(mb)))
    # 385 的"合并"= 三箱 AUC 的配对加权合并，**不是**全样本 AUC
    pooled = sum(a * w for a, w in parts) / sum(w for _, w in parts)
    chk("385 三箱配对加权合并 AUC", pooled, 0.997)
    chk("385 全样本 AUC（=381 口径）", G.sym_auc_ci([r["ecv"] for r in m12], [x[0] for x in hm])[0], 0.983)

    bad = [r for r in res if not r[0]]
    print("\n合计 %d 项，通过 %d，漂移 %d" % (len(res), len(res) - len(bad), len(bad)))
    if bad:
        print("漂移项：" + "；".join(b[1] for b in bad))
        return 2
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
