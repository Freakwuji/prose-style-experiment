# -*- coding: utf-8 -*-
"""抽出「八轴同时进带」的稿子（v6）：只用一个正当口径过滤，不逐轴调参。

口径：C3 = 0（人锚阳性率 25%，这里要求干脆不顶针）；600 ≤ 汉字数 ≤ 900；
      45 ≤ O3c ≤ 68；C2 ≥ 90；C ≤ 2.2；Bc ≤ 2.6；50 ≤ ci ≤ 68；len∈[600,900]。
池：conn2 批次1（v4）+ 批次2（v4e）+ r51 族（v5_51fam）。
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
SETS = {"v4": "conn2批次1", "v4g": "conn2批次2", "v4h": "场景1补抽", "v5_51fam": "r51族"}


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t), "len": len(hz(t))}


hits = []
for d, fam in SETS.items():
    for p in sorted((ROOT / "results" / "pool_n19" / d).glob("s*c*.md")):
        t = p.read_text(encoding="utf-8-sig")
        f = feat(t)
        if (f["C3"] == 0 and 600 <= f["len"] <= 900 and 45 <= f["O3c"] <= 68
                and f["C2"] >= 90 and f["C"] <= 2.2 and f["Bc"] <= 2.6 and 50 <= f["ci"] <= 68):
            hits.append((d, fam, p.name, t, f))

print("八轴同时进带：%d 份" % len(hits) if False else "八轴同时进带：%d 份" % len(hits))
print("来源：", {fam: sum(1 for h in hits if h[1] == fam) for fam in SETS.values()})
print("场景：", {s: sum(1 for h in hits if h[2][1] == s) for s in "12345"})
if hits:
    m = lambda k: st.median([h[4][k] for h in hits])  # noqa: E731
    print("中位：O3c %.1f  O3 %.0f  S1 %.1f  C2 %.0f  C %.2f  Bc %.2f  ci %.1f  len %d"
          % (m("O3c"), m("O3"), m("S1"), m("C2"), m("C"), m("Bc"), m("ci"), m("len")))
    od = ROOT / "results" / "band_pool" / "v6_eight"
    od.mkdir(parents=True, exist_ok=True)
    for f in od.glob("*.md"):
        f.unlink()
    for d, fam, name, t, _f in hits:
        (od / ("%s__%s" % (d, name))).write_text(t, encoding="utf-8")
    json.dump([{"from": h[0], "family": h[1], "file": h[2], "scene": h[2][1],
                **{k: round(v, 2) for k, v in h[4].items()}} for h in hits],
              open(ROOT / "results" / "band_pool" / "v6_eight_scores.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/band_pool/v6_eight/")
