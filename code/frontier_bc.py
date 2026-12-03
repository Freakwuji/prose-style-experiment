# -*- coding: utf-8 -*-
"""Bc 上限扫描：干净池（只取最终阶段产物）上，Bc 放多松才够 O3c 进带。

特征只算一次，然后按 Bc 上限逐档做距离择优（每场景 5 份），输出每档的八轴中位。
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

H = {"O3c": 55.9, "O3": 636.2, "S1": 40.0, "C2": 128.1, "C": 1.39, "Bc": 1.99, "ci": 58.3}
W = {"O3c": 1.0, "O3": 0.6, "S1": 0.5, "C2": 1.0, "C": 1.0, "Bc": 0.8, "ci": 1.0}
DIRS = ("v4", "v4b", "v4c")


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t), "len": len(hz(t))}


def dist(f: dict) -> float:
    return sum(W[k] * abs(f[k] - H[k]) / H[k] for k in H)


rows = []
for tag in DIRS:
    for p in sorted((ROOT / "results" / "pool_n19" / tag).glob("s*c*.md")):
        t = p.read_text(encoding="utf-8-sig")
        f = feat(t)
        if f["C3"] == 0 and f["len"] >= 600:
            rows.append((p.name[1], f))
print("干净池（C3=0、≥600 字）：%d 份" % len(rows))
print("%-10s %5s %6s %6s %6s %5s %5s %5s" % ("Bc 上限", "候选", "O3c", "O3", "C2", "C", "Bc", "ci"))
for bc in (2.0, 2.2, 2.4, 2.6, 2.8, 3.0, 3.2, 9.9):
    sub = [r for r in rows if r[1]["Bc"] <= bc and 45 <= r[1]["ci"] <= 75]
    if len(sub) < 25:
        print("%-10s %5d  （候选不足 25，跳过）" % ("Bc≤%.1f" % bc, len(sub)))
        continue
    picked = []
    for s in "12345":
        pool = sorted([r for r in sub if r[0] == s], key=lambda r: dist(r[1]))
        picked += pool[:5]
    if len(picked) < 20:
        print("%-10s %5d  （成稿不足 20，跳过）" % ("Bc≤%.1f" % bc, len(sub)))
        continue
    m = lambda k: st.median([r[1][k] for r in picked])  # noqa: E731
    print("%-10s %5d %6.1f %6.0f %6.0f %5.2f %5.2f %5.1f"
          % ("Bc≤%.1f" % bc, len(sub), m("O3c"), m("O3"), m("C2"), m("C"), m("Bc"), m("ci")))
