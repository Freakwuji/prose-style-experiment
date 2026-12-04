# -*- coding: utf-8 -*-
"""八轴命中：单边带 vs 双边带的差别（plans/145 的口径修正）。

原口径（plans/138）只给 C、Bc、C2、O3c 设了单边或半开区间：
  C ≤ 2.2、Bc ≤ 2.6、C2 ≥ 90、45 ≤ O3c ≤ 68
于是 C=0（一个比喻都没有）也算"进带"——但人锚 C=1.39，定律 2 说八轴都是带，两边都算超标。

双边口径：每条轴都要求落在**人锚的 [0.7, 1.4] 倍**里（C3 仍要求 0，篇幅 600–900）。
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

H = {"O3c": 55.9, "O3": 636.2, "S1": 40.0, "C2": 128.1, "C": 1.39, "Bc": 1.99, "ci": 58.3}


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t), "len": len(hz(t))}


def one_side(f: dict) -> bool:
    return (f["C3"] == 0 and 600 <= f["len"] <= 900 and 45 <= f["O3c"] <= 68
            and f["C2"] >= 90 and f["C"] <= 2.2 and f["Bc"] <= 2.6 and 50 <= f["ci"] <= 68)


def two_side(f: dict) -> bool:
    if f["C3"] != 0 or not (600 <= f["len"] <= 900):
        return False
    for k, v in H.items():
        if not (0.7 * v <= f[k] <= 1.4 * v):
            return False
    return True


def main() -> int:
    for tag in sys.argv[1:] or ["v6_eight", "v4g", "v4s4b", "v4a_sub"]:
        d = ROOT / "results" / "band_pool" / tag
        if not d.exists():
            d = ROOT / "results" / "pool_n19" / tag
        files = sorted(d.glob("*.md"))
        if not files:
            print("%-10s 无稿" % tag)
            continue
        a = b = clean = 0
        for p in files:
            f = feat(p.read_text(encoding="utf-8-sig"))
            if not (f["C3"] == 0 and 600 <= f["len"] <= 900):
                continue
            clean += 1
            a += one_side(f)
            b += two_side(f)
        print("%-10s n=%4d 干净=%4d ｜ 单边带命中 %3d（%.1f%%）｜ **双边带命中 %3d（%.1f%%）**"
              % (tag, len(files), clean, a, 100.0 * a / max(clean, 1), b, 100.0 * b / max(clean, 1)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
