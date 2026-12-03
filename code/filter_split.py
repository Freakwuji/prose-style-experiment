# -*- coding: utf-8 -*-
"""拆解过滤器：分别看 C3=0 与 len>=600 对池级中位的影响（别让口径悄悄改变结论）。"""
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

SETS = {"原批(v4,v4b,v4c)": ("v4", "v4b", "v4c"), "复现批(v4e)": ("v4e",), "r51族(v5_51fam)": ("v5_51fam",)}


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "C2": g("C2"), "C3": g("C3"), "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"],
            "ci": ci_rate(t), "S1": K.rates(t)["S1"], "len": len(hz(t))}


for label, dirs in SETS.items():
    rows = []
    for d in dirs:
        for p in sorted((ROOT / "results" / "pool_n19" / d).glob("s*c*.md")):
            rows.append(feat(p.read_text(encoding="utf-8-sig")))
    n = len(rows)
    f_c3 = [r for r in rows if r["C3"] == 0]
    f_len = [r for r in rows if r["len"] >= 600]
    f_both = [r for r in rows if r["C3"] == 0 and r["len"] >= 600]
    m = lambda sub, k: st.median([r[k] for r in sub]) if sub else float("nan")  # noqa: E731
    print("\n%s  n=%d" % (label, n))
    print("  %-14s %5s %6s %6s %6s %5s %5s %5s" % ("口径", "n", "O3c", "S1", "C2", "C", "Bc", "ci"))
    for tag, sub in (("全部", rows), ("C3=0", f_c3), ("len≥600", f_len), ("两者", f_both)):
        print("  %-14s %5d %6.1f %6.1f %6.0f %5.2f %5.2f %5.1f"
              % (tag, len(sub), m(sub, "O3c"), m(sub, "S1"), m(sub, "C2"), m(sub, "C"), m(sub, "Bc"), m(sub, "ci")))
    a = [r["O3c"] for r in rows if r["C3"] > 0]
    b = [r["O3c"] for r in rows if r["C3"] == 0]
    print("  C3>0 的稿子 O3c 中位 %.1f（n=%d）｜ C3=0 的 %.1f（n=%d）｜ 短稿(<600) 中位 %.1f（n=%d）"
          % (st.median(a) if a else float("nan"), len(a), st.median(b) if b else float("nan"), len(b),
             m([r for r in rows if r["len"] < 600], "O3c"), sum(1 for r in rows if r["len"] < 600)))
