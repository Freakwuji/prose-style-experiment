# -*- coding: utf-8 -*-
"""干净池的整池分布（不是择优 25 份）：中位 + 自举 95% 区间。

用途：plans/136 §3.2——用「整池中位」代替「选 25 份的中位」，因为后者在小候选池上不稳。
"""
import argparse
import random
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

ap = argparse.ArgumentParser()
ap.add_argument("--dirs", default="v4,v4b,v4c", help="逗号分隔的 results/pool_n19 子目录")
ap.add_argument("--label", default="")
DIRS = tuple(x for x in ap.parse_args().dirs.split(",") if x)
LABEL = ap.parse_args().label
H = {"O3c": 55.9, "O3": 636.2, "S1": 40.0, "C2": 128.1, "C": 1.39, "Bc": 1.99, "ci": 58.3}


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t), "len": len(hz(t))}


rows = []
for tag in DIRS:
    for p in sorted((ROOT / "results" / "pool_n19" / tag).glob("s*c*.md")):
        f = feat(p.read_text(encoding="utf-8-sig"))
        if f["C3"] == 0 and f["len"] >= 600:
            rows.append(f)


def ci95(vals, k=2000, seed=7):
    rnd = random.Random(seed)
    meds = sorted(st.median([rnd.choice(vals) for _ in vals]) for _ in range(k))
    return meds[int(0.025 * k)], meds[int(0.975 * k) - 1]


print("干净池 n=%d（C3=0、≥600 汉字）" % len(rows))
print("%-5s %6s %20s %8s" % ("量", "人锚", "整池中位 [95%CI]", "比值"))
for k in ("O3c", "O3", "S1", "C2", "C", "Bc", "ci"):
    vals = [r[k] for r in rows]
    lo, hi = ci95(vals)
    med = st.median(vals)
    print("%-5s %6.2f  %7.2f [%6.2f, %6.2f]  %5.0f%%"
          % (k, H[k], med, lo, hi, 100 * med / H[k]))

# 手工筛「八轴都不越界」的子集有多大
ok = [r for r in rows
      if 45 <= r["O3c"] <= 68 and r["C2"] >= 90 and r["C"] <= 2.2
      and r["Bc"] <= 2.6 and 50 <= r["ci"] <= 68 and 600 <= r["len"] <= 900]
print("\n八轴全在带内的份数：%d / %d（%.1f%%）" % (len(ok), len(rows), 100 * len(ok) / len(rows)))
if ok:
    print("  它们的场景分布：", {s: sum(1 for r in ok if r) for s in "12345"} and
          {s: len(ok) for s in []} or "")
    m = lambda k: st.median([r[k] for r in ok])  # noqa: E731
    print("  中位：O3c %.1f O3 %.0f S1 %.1f C2 %.0f C %.2f Bc %.2f ci %.1f"
          % (m("O3c"), m("O3"), m("S1"), m("C2"), m("C"), m("Bc"), m("ci")))
