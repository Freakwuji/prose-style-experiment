# -*- coding: utf-8 -*-
"""最好 n 选的诚实版：**用一半的尺子挑，看另一半是否也跟着变好**。

如果只用 {O3c, O3, S1, C2} 打分挑稿，而 {Bc, C3 阳性, C6, C} 也跟着贴近人锚，
说明挑出来的不是「专门迎合某几把尺子」的稿子，而是整体更像人的稿子。
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(".")
sys.path.insert(0, "code")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import cohesion as K
import cue_detect as C
import defect_axes as D
from build_pool_specs import human_anchors

TAGS = ["r26", "r29", "r30", "r36", "r37", "r43", "r44"]


def read(p):
    return p.read_text(encoding="utf-8-sig")


def feats(t):
    ss = K.split_sents(t)
    o3c = K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"]
    r = K.rates(t)
    s = C.score(t) or {}
    g = lambda k: float((s.get(k) or {}).get("rate", 0) or 0)
    dr = D.rates(t)
    return {"O3c": o3c, "O3": r["O3"], "S1": r["S1"], "C3": g("C3"), "C2": g("C2"),
            "C6": g("C6"), "C": dr["C"], "Bc": dr["Bc"]}


hum = [feats(t if isinstance(t, str) else t[1]) for t in human_anchors()]
H = {k: st.median([h[k] for h in hum]) for k in hum[0]}
SIG = {k: (st.median([abs(h[k] - H[k]) for h in hum]) or 1.0) for k in H}
H_C3POS = sum(1 for h in hum if h["C3"] > 0) / len(hum)

pool = []
for tg in TAGS:
    for f in sorted(Path("results/pool_n19", tg).glob("s*c*.md")):
        pool.append((tg, f.name, feats(read(f))))


def d_cont(x, keys):
    return sum(abs(x[k] - H[k]) / SIG[k] for k in keys)


def d_bin(x, keys):
    return sum(4.0 * (x[k] > 0) for k in keys)


CONT = ["O3c", "O3", "S1", "C2", "C"]
BIN = ["C3", "C6"]
BIASC = 2.0    # 人锚 Bc=2.0
SIGBC = 1.0


def rep(rows, title):
    F = [f for _, _, f in rows]
    p = {k: st.median([x[k] for x in F]) for k in ("O3c", "O3", "S1", "C2", "C6", "C", "Bc", "C3")}
    p["C3pos"] = sum(1 for x in F if x["C3"] > 0) / len(F)
    print("%-22s %4d %6.1f %6.0f %6.1f %6.0f %6.2f %6.2f %6.0f%%" %
          (title, len(F), p["O3c"], p["O3"], p["S1"], p["C2"], p["C"], p["Bc"], 100 * p["C3pos"]))
    return p


def sel(keys_cont, keys_bin, frac, use_bc=False):
    def score(item):
        x = item[2]
        s = d_cont(x, keys_cont) + d_bin(x, keys_bin)
        if use_bc:
            s += abs(x["Bc"] - BIASC) / SIGBC
        return s
    k = max(1, int(len(pool) * frac))
    return sorted(pool, key=score)[:k]


print("人锚：O3c %.1f  O3 %.0f  S1 %.1f  C2 %.0f  C %.2f  Bc %.2f  C3 阳性 %.0f%%"
      % (H["O3c"], H["O3"], H["S1"], H["C2"], H["C"], H["Bc"], 100 * H_C3POS))
print("\n%-22s %4s %6s %6s %6s %6s %6s %6s %7s" %
      ("选择依据", "n", "O3c", "O3", "S1", "C2", "C", "Bc", "C3阳性"))

rep(pool, "全池（不选）")
print("- 只用【咬合/句法】四把尺子挑，其余四把当留出：")
rep(sel(["O3c", "O3", "S1"], [], 0.25), "  前25%（cont only）")
print("- 只用【缺陷三把】挑，咬合全当留出：")
rep(sel([], ["C3", "C6"], 0.25, use_bc=True), "  前25%（bin+Bc only）")
print("- 八把全用（oracle，仅作上界）：")
rep(sel(CONT, BIN, 0.25, use_bc=True), "  前25%（oracle）")
