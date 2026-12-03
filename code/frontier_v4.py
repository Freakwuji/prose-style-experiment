# -*- coding: utf-8 -*-
"""八轴前沿：在 v4 成品池里按 C2（短句密度）分档，看 O3c 怎么陪它一起动。

用途：给「两条对照臂」一个定量说法——同一批稿子里，短句越密，咬合越低。
"""
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K            # noqa: E402
import cue_detect as C          # noqa: E402
import defect_axes as D         # noqa: E402
from check_rounds import ci_rate   # noqa: E402
from defect_axes import hz      # noqa: E402


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t), "len": len(hz(t))}


rows = []
for tag in ("v4", "v4b"):
    for p in sorted((ROOT / "results" / "pool_n19" / tag).glob("s*c*.md")):
        f = feat(p.read_text(encoding="utf-8-sig"))
        if f["Bc"] <= 3.0 and 45 <= f["ci"] <= 75 and f["C3"] == 0 and f["len"] >= 600:
            rows.append(f)
print("池（带内＋C3=0＋≥600字）：%d 份" % len(rows))
print("人锚      O3c  55.9  O3   636  S1 40.0  C2  128  C 1.39  Bc 1.99  ci 58.3")
print("%-10s %5s %6s %6s %6s %5s %5s %5s" % ("C2 档", "n", "O3c", "O3", "S1", "C", "Bc", "ci"))
for lo in (0, 70, 85, 100, 115, 130):
    sub = [r for r in rows if r["C2"] >= lo]
    if len(sub) < 5:
        continue
    m = lambda k: st.median([r[k] for r in sub])  # noqa: E731
    print("%-10s %5d %6.1f %6.0f %6.1f %5.2f %5.2f %5.1f"
          % ("C2≥%d" % lo, len(sub), m("O3c"), m("O3"), m("S1"), m("C"), m("Bc"), m("ci")))

# 反方向：按 O3c 分档
print()
print("%-10s %5s %6s %6s %6s %5s %5s %5s" % ("O3c 档", "n", "O3c", "O3", "C2", "S1", "C", "ci"))
for lo in (0, 40, 45, 50, 55):
    sub = [r for r in rows if r["O3c"] >= lo]
    if len(sub) < 5:
        continue
    m = lambda k: st.median([r[k] for r in sub])  # noqa: E731
    print("%-10s %5d %6.1f %6.0f %6.0f %5.1f %5.2f %5.1f"
          % ("O3c≥%d" % lo, len(sub), m("O3c"), m("O3"), m("C2"), m("S1"), m("C"), m("ci")))
