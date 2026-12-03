# -*- coding: utf-8 -*-
"""v4 成品集：合 v4（k1-120）+ v4b（场景4/5 k121-240），八轴过滤后每场景取 5 份。

筛选：带内（Bc≤3.0、ci 45–75）＋ C3=0 ＋ ≥600 汉字 ＋ C2≥90（补短句密度）。
若 C2 门槛让场景 4/5 不够，逐步放宽并在输出里标出实际门槛。
"""
import json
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


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t), "len": len(hz(t))}


def main() -> int:
    rows = []
    for tag in ("v4", "v4b"):
        for p in sorted((ROOT / "results" / "pool_n19" / tag).glob("s*c*.md")):
            t = p.read_text(encoding="utf-8-sig")
            rows.append((tag, p.name, t, feat(t)))

    def pick(c2_min: float, bc_max: float = 3.0) -> dict:
        out = {}
        for s in "12345":
            out[s] = [r for r in rows if r[1][1] == s and r[3]["Bc"] <= bc_max
                      and 45 <= r[3]["ci"] <= 75 and r[3]["C3"] == 0
                      and r[3]["len"] >= 600 and r[3]["C2"] >= c2_min]
        return out

    c2_min = 90.0
    cand = pick(c2_min)
    while c2_min > 0 and min(len(v) for v in cand.values()) < 5:
        c2_min -= 10
        cand = pick(c2_min)
    print("C2 门槛最终 %.0f ｜ 各场景可用：%s ｜ 池 %d/%d"
          % (c2_min, {s: len(cand[s]) for s in "12345"}, sum(len(v) for v in cand.values()), len(rows)))

    rnd = random.Random(20261204)
    picked = []
    for s in "12345":
        pool = cand[s][:]
        rnd.shuffle(pool)
        picked += pool[:5]

    m = lambda k: st.median([r[3][k] for r in picked])  # noqa: E731
    print("v4 成品 n=%d ｜ O3c %.1f O3 %.0f S1 %.1f C2 %.0f C %.2f Bc %.2f ci %.1f len %d C3阳性 0%%"
          % (len(picked), m("O3c"), m("O3"), m("S1"), m("C2"), m("C"), m("Bc"), m("ci"), m("len")))

    od = ROOT / "results" / "band_pool" / "v4_full"
    od.mkdir(parents=True, exist_ok=True)
    for f in od.glob("*.md"):
        f.unlink()
    for tag, name, t, f in picked:
        (od / ("%s__%s" % (tag, name))).write_text(t, encoding="utf-8")
    json.dump([{"tag": r[0], "file": r[1], "scene": r[1][1],
                **{k: round(v, 2) for k, v in r[3].items()}} for r in picked],
              open(ROOT / "results" / "band_pool" / "v4_full_scores.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/band_pool/v4_full/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
