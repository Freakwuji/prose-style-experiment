# -*- coding: utf-8 -*-
"""场景 1 为什么八轴命中 0：逐轴看它离人锚多远（对比其它场景）。"""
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

H = {"O3c": 55.9, "O3": 636.2, "S1": 40.0, "C2": 128.1, "C": 1.39, "Bc": 1.99, "ci": 58.3}


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t), "len": len(hz(t))}


rows = {}
for d in ("v4g", "v4"):
    for p in sorted((ROOT / "results" / "pool_n19" / d).glob("s*c*.md")):
        f = feat(p.read_text(encoding="utf-8-sig"))
        if f["C3"] == 0 and 600 <= f["len"] <= 900:
            rows.setdefault(p.name[1], []).append(f)

print("%-4s %5s %7s %7s %7s %7s %6s %6s %6s" % ("场景", "n", "O3c", "O3", "S1", "C2", "C", "Bc", "ci"))
for s in "12345":
    sub = rows.get(s, [])
    if not sub:
        continue
    m = lambda k: st.median([r[k] for r in sub])  # noqa: E731
    print("%-4s %5d %7.1f %7.0f %7.1f %7.0f %6.2f %6.2f %6.1f"
          % (s, len(sub), m("O3c"), m("O3"), m("S1"), m("C2"), m("C"), m("Bc"), m("ci")))

print("\n逐轴「离带」比例（带 = 人锚 ±20%，C3 要求 0、len 600–900 已满足）：")
print("%-4s %6s %6s %6s %6s %6s %6s %6s" % ("场景", "O3c", "O3", "S1", "C2", "C", "Bc", "ci"))
for s in "12345":
    sub = rows.get(s, [])
    if not sub:
        continue
    out = []
    for k in ("O3c", "O3", "S1", "C2", "C", "Bc", "ci"):
        lo, hi = 0.8 * H[k], 1.2 * H[k]
        out.append(100.0 * sum(1 for r in sub if not (lo <= r[k] <= hi)) / len(sub))
    print("%-4s " % s + " ".join("%5.0f%%" % x for x in out) + "   （%d 份）" % len(sub))
