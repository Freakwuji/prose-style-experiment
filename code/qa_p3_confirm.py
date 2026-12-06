# -*- coding: utf-8 -*-
"""确认 `edge_cv` / `clause_per_sent` 的近完美区分（`plans/381`，零调用）。

方向无关判据：S=|AUC-0.5|。在 380 的 B 半上重判，并在场景 3/4 的两条新臂上确认。

用法：python -X utf8 code/qa_p3_confirm.py
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import build_pool_specs as BPS   # noqa: E402
import qa_p3_intra as P          # noqa: E402

BASE = P.BASE
NEW = ["edge_mean", "edge_cv", "long_edge_frac", "short_edge_frac", "run_max",
       "tri_entropy", "clause_per_sent", "clause_per_sent_sd", "sent_skew", "sent_kurt"]
ARMS = [("a_p12_v2", "场景1(380原臂)"), ("a_p18_s3_base", "场景3"), ("a_p13_s4_base", "场景4")]


def load(tag):
    d = ROOT / "results" / "pool_n19" / tag
    fs = [f for f in sorted(d.glob("s*c*.md")) if ".skel" not in f.name and ".meta" not in f.name]
    return [P.feats(f.read_text(encoding="utf-8-sig")) for f in fs]


def main() -> int:
    hum = [P.feats(t) for t in BPS.human_anchors(40)]
    print("人类 %d 条" % len(hum))
    rows = {}
    for tag, name in ARMS:
        rows[name] = load(tag)
        print("  %-14s %s n=%d" % (name, tag, len(rows[name])))

    a = rows["场景1(380原臂)"]
    B = a[1::2]
    print("\n=== 380 的 B 半（方向无关，S=|AUC-0.5|）===")
    sb, cb = {}, {}
    for k in BASE + NEW:
        auc, ci = P.auc_ci(B, hum, k)
        sb[k], cb[k] = abs(auc - 0.5), (auc, ci)
    baseS = max(sb[k] for k in BASE)
    print("  基线 max S = %.3f（%s）" % (baseS, max(BASE, key=lambda k: sb[k])))
    order = sorted(NEW, key=lambda k: -sb[k])
    for k in order[:5]:
        auc, ci = cb[k]
        sym = max(auc, 1 - auc)
        lo, hi = ci
        excl = not (lo <= 0.5 <= hi)
        print("  %-17s AUC %.3f（对称 %.3f）S %.3f CI[%.2f,%.2f]%s"
              % (k, auc, sym, sb[k], lo, hi, " 显著" if excl else ""))
    best = order[0]
    j1 = sb[best] > baseS and not (cb[best][1][0] <= 0.5 <= cb[best][1][1])
    symbest = max(cb[best][0], 1 - cb[best][0])
    print("  J1：%s（%s S=%.3f vs 基线 %.3f）" % ("成立" if j1 else "未能证明", best, sb[best], baseS))
    print("  J2：对称 AUC %.3f %s 0.823" % (symbest, "≥" if symbest >= 0.823 else "<"))

    print("\n=== J3：跨场景确认（对称 AUC）===")
    for k in ("edge_cv", "clause_per_sent", "clause_per_sent_sd", "sent_skew"):
        line = "  %-19s" % k
        vals = []
        for name in [n for _, n in ARMS]:
            auc, ci = P.auc_ci(rows[name], hum, k)
            sym = max(auc, 1 - auc)
            vals.append(sym)
            line += "  %s %.3f" % (name.split("(")[0], sym)
        d = max(vals) - min(vals)
        print(line + "   极差 %.3f%s" % (d, " ⇒ 臂间不稳" if d > 0.05 else ""))

    print("\n=== 副检查：clause_per_sent 匹配后 edge_cv 还在不在 ===")
    hv = [d["edge_cv"] for d in hum]
    bv = [d["edge_cv"] for d in B]
    hm = st.mean([d["clause_per_sent"] for d in hum])
    bm = st.mean([d["clause_per_sent"] for d in B])
    print("  人类 clause_per_sent 均 %.2f / 机器 %.2f" % (hm, bm))
    print("  人类 edge_cv 中位 %.3f / 机器 %.3f" % (st.median(hv), st.median(bv)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
