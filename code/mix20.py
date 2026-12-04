# -*- coding: utf-8 -*-
"""§四1c 逆向混合：把 11 份八轴命中稿里 20% 的句子换成真人句，看是否仍进带。

为什么做这个：`auc8d.py` 显示这 11 份的八轴 z 距离中位 1.25，比人锚自己的 p10（1.63）还小
——它们贴在**人锚中心**上（选择偏倚的指纹）。那么掺一点真人句进去，它们会：
  (a) 仍进带 → 说明贴近中心这件事是稳的（只是「太居中」而非「脆」）；
  (b) 掉出带 → 说明这 11 份是靠八轴联合的窄窗口凑出来的，一动就散。
两种结果都能判定，所以这个实验有信息量。
"""
import json
import random
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K            # noqa: E402
import cue_detect as C          # noqa: E402
import defect_axes as D         # noqa: E402
from check_rounds import ci_rate, human_anchors   # noqa: E402

H = {"O3c": 55.9, "O3": 636.2, "S1": 40.0, "C2": 128.1, "C": 1.39, "Bc": 1.99, "ci": 58.3}
SPLIT = re.compile(r"(?<=[。！？])")


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C3": g("C3"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t)}


def in_band(f: dict) -> bool:
    return (f["C3"] == 0 and 45 <= f["O3c"] <= 68 and f["C2"] >= 90
            and f["C"] <= 2.2 and f["Bc"] <= 2.6 and 50 <= f["ci"] <= 68)


def main() -> int:
    hits = sorted((ROOT / "results" / "band_pool" / "v6_eight").glob("*.md"))
    if not hits:
        print("没有 v6_eight 稿")
        return 1
    hum_t = [t if isinstance(t, str) else t[1] for t in human_anchors()]
    hum_sents = [s for t in hum_t for s in SPLIT.split(t) if len(s.strip()) >= 8]
    rng = random.Random(20261204)

    print("命中稿 %d 份 ｜ 真人句池 %d 句" % (len(hits), len(hum_sents)))
    rows, keep = [], 0
    for p in hits:
        t = p.read_text(encoding="utf-8-sig")
        ss = [s for s in SPLIT.split(t) if s.strip()]
        n_swap = max(1, round(0.2 * len(ss)))
        idx = sorted(rng.sample(range(len(ss)), min(n_swap, len(ss))))
        mixed = list(ss)
        for i in idx:
            mixed[i] = rng.choice(hum_sents)
        t2 = "\n\n".join("".join(mixed[j:j + 3]) for j in range(0, len(mixed), 3))
        f0, f1 = feat(t), feat(t2)
        ok = in_band(f1)
        keep += ok
        rows.append({"file": p.name, "swap": len(idx), "base": {k: round(v, 2) for k, v in f0.items()},
                     "mixed": {k: round(v, 2) for k, v in f1.items()}, "still_in_band": ok})
        print("  %-22s 换 %d 句 ｜ O3c %.1f→%.1f  C2 %.0f→%.0f  Bc %.2f→%.2f  ci %.0f→%.0f  %s"
              % (p.name, len(idx), f0["O3c"], f1["O3c"], f0["C2"], f1["C2"],
                 f0["Bc"], f1["Bc"], f0["ci"], f1["ci"], "仍在带" if ok else "出带"))
    print("\n掺 20%% 真人句后仍进带：%d / %d" % (keep, len(hits)))
    json.dump(rows, open(ROOT / "results" / "mix20.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/mix20.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
