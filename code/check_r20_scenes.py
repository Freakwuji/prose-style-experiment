# -*- coding: utf-8 -*-
"""r20 的逐场景分解：说明「单场景对」会高估（r19 在 s1/s2 上 49.4，五场景汇总 43.0）。"""
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, "code")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import cohesion as K
import cue_detect as C
import defect_axes as D

def read(p):
    return p.read_text(encoding="utf-8-sig")

def head_o3c(t, n=20):
    ss = K.split_sents(t)
    return K.char_overlap("".join(ss[:n]))["O3c"] if len(ss) >= n else None

print("%-5s %6s %6s %6s %6s %6s %6s %6s" % ("场景", "r20_n", "O3c", "O3", "S1", "C3", "C2", "Bc"))
rows = []
for sc in (1, 2, 3, 4, 5):
    rs = [read(f) for f in sorted(Path("results/pool_n19/r20").glob("s%dc*.md" % sc))]
    ns = [read(f) for f in sorted(Path("results/pool_200").glob("s%dn13_*.md" % sc))]
    def med(texts):
        o = [x for x in (head_o3c(t) for t in texts) if x is not None]
        return (st.median(o) if o else None,
                st.median([K.rates(t)["O3"] for t in texts]),
                st.median([K.rates(t)["S1"] for t in texts]),
                st.median([float(((C.score(t) or {}).get("C3") or {}).get("rate", 0) or 0) for t in texts]),
                st.median([float(((C.score(t) or {}).get("C2") or {}).get("rate", 0) or 0) for t in texts]),
                st.median([D.rates(t)["Bc"] for t in texts]))
    a = med(rs); b = med(ns)
    rows.append((sc, a, b))
    print("%-5s %6d %6.1f %6.1f %6.1f %6.1f %6.1f %6.1f   ← N13 同场景：O3c %.1f / O3 %.1f"
          % (sc, len(rs), a[0], a[1], a[2], a[3], a[4], a[5], b[0], b[1]))
print("\n逐场景 O3c 极差：%.1f（%s）" % (max(r[1][0] for r in rows) - min(r[1][0] for r in rows),
                                    ", ".join("s%d %.1f" % (r[0], r[1][0]) for r in rows)))
