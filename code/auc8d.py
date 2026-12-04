# -*- coding: utf-8 -*-
"""§四1b：八轴（而非单轴 O3c）判别力的 AUC + bootstrap CI。

背景：`check_rounds.py` 报的 `人锚 vs v6e AUC 0.455` 是**单轴 O3c（等长校正）**的口径，
不是「八轴上不可分」。这里补真正的多维口径：

  · 用**人锚自己**的均值/标准差做 z 标准化（不看机器侧，避免双重使用标签）；
  · 距离 = 八轴 z 的欧氏距离（每个轴等权）；
  · AUC = P(机器稿距离 > 人锚稿距离)（越接近 0.5 越不可分）；
  · CI = 两组各自有放回重采样 2000 次。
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
from check_rounds import ci_rate, human_anchors, read   # noqa: E402
from defect_axes import hz      # noqa: E402

AX = ("O3c", "O3", "S1", "C2", "C", "Bc", "ci", "C6")
H = {"O3c": 55.9, "O3": 636.2, "S1": 40.0, "C2": 128.1, "C": 1.39, "Bc": 1.99, "ci": 58.3, "C6": 0.0}


def feat(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    ss = K.split_sents(t)
    return {"O3c": K.char_overlap("".join(ss[:20]))["O3c"] if len(ss) >= 20 else K.char_overlap(t)["O3c"],
            "O3": K.rates(t)["O3"], "S1": K.rates(t)["S1"], "C2": g("C2"), "C6": g("C6"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t)}


def dist(f: dict, mu: dict, sd: dict) -> float:
    return sum(((f[k] - mu[k]) / sd[k]) ** 2 for k in AX) ** 0.5


def auc(pos: list[float], neg: list[float]) -> float:
    """P(pos > neg)，平局算 0.5。"""
    if not pos or not neg:
        return float("nan")
    s = 0.0
    for a in pos:
        for b in neg:
            s += 1.0 if a > b else (0.5 if a == b else 0.0)
    return s / (len(pos) * len(neg))


def main() -> int:
    hum_t = [t if isinstance(t, str) else t[1] for t in human_anchors()]
    hum = [feat(t) for t in hum_t]
    mu = {k: st.mean(f[k] for f in hum) for k in AX}
    sd = {k: (st.stdev([f[k] for f in hum]) or 1.0) for k in AX}
    dh = [dist(f, mu, sd) for f in hum]

    print("八轴 z 距离口径（人锚 %d 份自标准化，等权欧氏）" % len(hum))
    print("人锚距离：中位 %.2f ｜ p10 %.2f ｜ p90 %.2f" % (st.median(dh), sorted(dh)[len(dh) // 10],
                                                    sorted(dh)[9 * len(dh) // 10]))
    out = {"human": {"median": round(st.median(dh), 3), "n": len(dh)}, "groups": {}}

    for tag in sys.argv[1:] or ["v6e"]:
        d = ROOT / "results" / "pool_n19" / tag
        if not d.exists():
            d = ROOT / "results" / "band_pool" / tag
        texts = [read(p) for p in sorted(d.glob("*.md"))]
        if not texts:
            print("  %s：无稿" % tag)
            continue
        dm = [dist(feat(t), mu, sd) for t in texts]
        a = auc(dm, dh)                     # 机器离人更远 → AUC > 0.5
        rng = random.Random(20261204)
        bs = []
        for _ in range(2000):
            rp = [rng.choice(dm) for _ in dm]
            rn = [rng.choice(dh) for _ in dh]
            bs.append(auc(rp, rn))
        bs.sort()
        lo, hi = bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs))]
        # 单轴 AUC 对照
        single = {}
        for k in AX:
            g = [feat(t)[k] for t in texts]
            single[k] = round(max(auc(g, [f[k] for f in hum]), 1 - auc(g, [f[k] for f in hum])), 3)
        print("  %-6s n=%3d  距离中位 %.2f ｜ 八轴 AUC %.3f [%.3f, %.3f] ｜ 单轴双向 AUC 最高 %s"
              % (tag, len(dm), st.median(dm), a, lo, hi,
                 max(single, key=lambda k: single[k]) + " %.3f" % single[max(single, key=lambda k: single[k])]))
        out["groups"][tag] = {"n": len(dm), "median_dist": round(st.median(dm), 3),
                              "auc8": round(a, 3), "ci": [round(lo, 3), round(hi, 3)],
                              "single_axis_auc": single}
    json.dump(out, open(ROOT / "results" / "auc8d.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ results/auc8d.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
