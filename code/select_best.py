# -*- coding: utf-8 -*-
"""最好 n 选（best-of-n by human similarity）：不生成，只从已有稿子里按「像人」筛。

候选池：r26 配置 190 份（r26/r29/r30/r36/r37）+ holdobj 配置 80 份（r43/r44）。
打分：八项相对人锚的归一化偏差（O3c↑/C2↑ 用 نسبة，O3 等↓ 用比值；C3/C6 用「是否为零」）。
输出：全池 / 前 50% / 前 25% / 前 10% 四档的剖面，看**筛出来的稿子能否整体贴住人锚**。

这检验的是：装置的方差（O3c SD≈5、C3 阳性率 49%）能否靠「多生成几份挑一份」变成能力。
"""
import json
import re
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
# 人锚自身在各量上的离散度（用来归一化：偏差以「人的自然波动」为单位）
SIG = {k: (st.median([abs(h[k] - H[k]) for h in hum]) or 1.0) for k in H}
H_C3POS = sum(1 for h in hum if h["C3"] > 0) / len(hum)

docs = []
for tg in TAGS:
    for f in sorted(Path("results/pool_n19", tg).glob("s*c*.md")):
        docs.append((tg, f.name, read(f)))


def dist(x):
    """相对人锚的归一化偏差；C3 按「有没有」二值算。"""
    d = 0.0
    for k in ("O3c", "O3", "S1", "C2", "Bc"):
        d += abs(x[k] - H[k]) / SIG[k]
    d += 4.0 * (x["C6"] > 0) + 4.0 * (x["C3"] > 0) + abs(x["C"] - H[k if False else "C"]) / SIG["C"]
    return d


scored = sorted(((dist(feats(t)), tg, name, t) for tg, name, t in docs), key=lambda z: z[0])


def profile(rows):
    F = [feats(t) for _, _, _, t in rows]
    out = {}
    for k in ("O3c", "O3", "S1", "C3", "C2", "C6", "C", "Bc"):
        out[k] = st.median([x[k] for x in F])
    out["C3pos"] = sum(1 for x in F if x["C3"] > 0) / len(F)
    out["n"] = len(F)
    return out


def sim(a, h):
    if h == 0:
        return 100.0 if a == 0 else 0.0
    if a == 0:
        return 0.0
    return 100.0 * min(abs(a), abs(h)) / max(abs(a), abs(h))


print("人锚基准：O3c %.1f  O3 %.0f  S1 %.1f  C2 %.0f  C %.2f  Bc %.2f  C3 阳性 %.0f%%"
      % (H["O3c"], H["O3"], H["S1"], H["C2"], H["C"], H["Bc"], 100 * H_C3POS))
print("\n%-14s %5s %6s %6s %6s %6s %6s %6s %6s %7s %7s" %
      ("档位", "n", "O3c", "O3", "S1", "C2", "C6", "C", "Bc", "C3阳性", "平均相似"))
for label, frac in [("全池", 1.0), ("前 50%", 0.5), ("前 25%", 0.25), ("前 10%", 0.10)]:
    k = max(1, int(len(scored) * frac))
    rows = [(0, 0, 0, tx) for _, _, _, tx in scored[:k]]
    p = profile(rows)
    sims = [sim(p[key], H[key]) for key in ("O3c", "O3", "S1", "C2", "C", "Bc")]
    sims += [100.0 if (p["C3pos"] <= H_C3POS + 0.05) else 0.0, 100.0 if p["C6"] == 0 else 0.0]
    print("%-14s %5d %6.1f %6.0f %6.1f %6.0f %6.1f %6.2f %6.2f %6.0f%% %6.1f%%" %
          (label, p["n"], p["O3c"], p["O3"], p["S1"], p["C2"], p["C6"], p["C"], p["Bc"],
           100 * p["C3pos"], st.mean(sims)))

json.dump({"human": H, "c3pos_human": H_C3POS,
           "cuts": {lab: profile([(0, 0, 0, tx) for _, _, _, tx in scored[:max(1, int(len(scored) * f))]])
                    for lab, f in [("all", 1.0), ("top50", .5), ("top25", .25), ("top10", .1)]}},
          open("results/bestofn.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("\n→ results/bestofn.json")
