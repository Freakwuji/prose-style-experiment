# -*- coding: utf-8 -*-
"""按「离人锚的八轴归一化距离」选稿（v4 池 + v3 池合池）。

教训（plans/133 §3 的修正）：分档中位数会伪造权衡；散点上 r(C2,O3c) 只有 −0.10。
所以不设阈值，直接对每份稿算到人锚的加权相对距离，取每场景最近的 5 份。

人锚：O3c 55.9、O3 636.2、S1 40.0、C2 128.1、C 1.39、Bc 1.99、ci 58.3、len 660。
硬约束：C3=0（顶针阳性在人工稿里只有 25%，这里要求 0）、len ≥ 600。
"""
import json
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
W = {"O3c": 1.0, "O3": 0.6, "S1": 0.5, "C2": 1.0, "C": 1.0, "Bc": 0.8, "ci": 1.0}
DIRS = ("v4", "v4b", "v4c", "s1_60b", "zero60b")


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t), "len": len(hz(t))}


def dist(f: dict) -> float:
    return sum(W[k] * abs(f[k] - H[k]) / H[k] for k in H)


rows, seen = [], set()
for tag in DIRS:
    d = ROOT / "results" / "pool_n19" / tag
    if not d.is_dir():
        continue
    for p in sorted(d.glob("s*c*.md")):
        key = p.name
        if (tag == "v4" or tag == "v3") and key in seen:
            continue
        t = p.read_text(encoding="utf-8-sig")
        f = feat(t)
        if f["C3"] != 0 or f["len"] < 600 or f["Bc"] > 2.6 or not (50 <= f["ci"] <= 68):
            continue
        rows.append((tag, p.name, p.name[1], t, f))
    seen.update(p.name for p in d.glob("s*c*.md"))

print("候选（C3=0 且 ≥600 字）：%d 份" % len(rows))
print("各场景：", {s: sum(1 for r in rows if r[2] == s) for s in "12345"})

rnd = __import__("random").Random(20261204)
picked = []
for s in "12345":
    pool = [r for r in rows if r[2] == s]
    pool.sort(key=lambda r: dist(r[4]))
    picked += pool[:5]
    if pool:
        print("  场景 %s：取前 5（该场景共 %d），距离 %.3f–%.3f"
              % (s, len(pool), dist(pool[0][4]), dist(pool[min(4, len(pool) - 1)][4])))

m = lambda k: st.median([r[4][k] for r in picked])  # noqa: E731
print("\n成品 n=%d ｜ O3c %.1f  O3 %.0f  S1 %.1f  C2 %.0f  C %.2f  Bc %.2f  ci %.1f  len %d"
      % (len(picked), m("O3c"), m("O3"), m("S1"), m("C2"), m("C"), m("Bc"), m("ci"), m("len")))
print("八轴相对距离中位：%.3f（越小越像人）" % st.median([dist(r[4]) for r in picked]))

od = ROOT / "results" / "band_pool" / "v5_near"
od.mkdir(parents=True, exist_ok=True)
for f in od.glob("*.md"):
    f.unlink()
for tag, name, _s, t, _f in picked:
    (od / ("%s__%s" % (tag, name))).write_text(t, encoding="utf-8")
json.dump([{"tag": r[0], "file": r[1], "scene": r[2], "dist": round(dist(r[4]), 3),
            **{k: round(v, 2) for k, v in r[4].items()}} for r in picked],
          open(ROOT / "results" / "band_pool" / "v5_near_scores.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/band_pool/v5_near/")
