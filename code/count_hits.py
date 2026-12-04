# -*- coding: utf-8 -*-
"""对任意目录算「八轴进带」命中数（严格口径），用于新批次的快速读数。

与 pick_v6_eight.py 同一口径：C3=0、600≤len≤900、45≤O3c≤68、C2≥90、C≤2.2、Bc≤2.6、ci 50–68。
"""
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
    for tag in sys.argv[1:]:
        d = ROOT / "results" / "pool_n19" / tag
        if not d.exists():
            d = ROOT / "results" / "band_pool" / tag
        files = sorted(d.glob("*.md"))
        if not files:
            print("%-10s 无稿" % tag)
            continue
        n = hit = filt = 0
        per = {}
        for p in files:
            f = feat(p.read_text(encoding="utf-8-sig"))
            n += 1
            if not (f["C3"] == 0 and 600 <= f["len"] <= 900):
                continue
            filt += 1
            if (45 <= f["O3c"] <= 68 and f["C2"] >= 90 and f["C"] <= 2.2
                    and f["Bc"] <= 2.6 and 50 <= f["ci"] <= 68):
                hit += 1
                s = p.name[1]
                per[s] = per.get(s, 0) + 1
        print("%-10s n=%4d 干净=%4d 八轴命中=%3d（%.1f%%） 场景 %s"
              % (tag, n, filt, hit, 100.0 * hit / max(filt, 1),
                 " ".join("%s:%d" % (k, per[k]) for k in sorted(per)) or "—"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
