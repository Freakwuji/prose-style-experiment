"""P35：用与 plans/248 相同的统计量量化分档线不确定带（`plans/287`）。纯本地。

统计量：两池合并、200 次半拆 LDA AUC。三个作者对各算一次 + 按作品 bootstrap。
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from qq_author_auc import half_auc  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
REF = ROOT / "results" / "qq_reference_line.json"
OUT = ROOT / "results" / "qq_ref_band.json"
BOOT = 300
SEED = 35


def load():
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw, bya = defaultdict(list), defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
        bya[r["w"].split("/")[0]].append(r["x"])
    return ({w: np.array(v, float) for w, v in byw.items()},
            {a: np.array(v, float) for a, v in bya.items()})


def pooled_boot(byw, a: str, b: str, rng, reps=BOOT):
    """按作品 bootstrap：每轮重抽作品，拼池后算合并半拆 AUC。"""
    wa = [w for w in byw if w.split("/")[0] == a]
    wb = [w for w in byw if w.split("/")[0] == b]
    vals = []
    for _ in range(reps):
        pa = rng.choice(len(wa), len(wa), replace=True)
        pb = rng.choice(len(wb), len(wb), replace=True)
        A = np.vstack([byw[wa[i]] for i in pa])
        B = np.vstack([byw[wb[i]] for i in pb])
        v = half_auc(A, B, 60)
        if v == v:
            vals.append(v)
    return vals


def main() -> int:
    byw, bya = load()
    authors = sorted(bya)
    print("作者块数：%s" % {a: len(bya[a]) for a in authors})
    ref = json.loads(REF.read_text(encoding="utf-8"))
    refp = {p[0]: p[1] for p in ref["pairs"]}
    rng = np.random.default_rng(SEED)
    rows, allci = [], []
    print("\n%-14s %8s %8s %22s" % ("作者对", "点估计", "plans/248", "作品 bootstrap 95%CI"))
    for i in range(len(authors)):
        for j in range(i + 1, len(authors)):
            a, b = authors[i], authors[j]
            pt = half_auc(bya[a], bya[b], 200)
            vals = pooled_boot(byw, a, b, rng)
            lo, hi = (np.percentile(vals, 2.5), np.percentile(vals, 97.5)) if vals else (np.nan, np.nan)
            key = "%s/%s" % (a, b)
            old = refp.get(key, refp.get("%s/%s" % (b, a), float("nan")))
            rows.append({"pair": key, "auc": float(pt), "plans248": old,
                         "ci": [float(lo), float(hi)], "n_boot": len(vals)})
            allci.append((float(lo), float(hi)))
            print("%-14s %8.3f %8.3f %22s" % (key, pt, old, "%.3f–%.3f" % (lo, hi)))
    pts = [r["auc"] for r in rows]
    spread = max(pts) - min(pts)
    band = [min(c[0] for c in allci), max(c[1] for c in allci)]
    width = [c[1] - c[0] for c in allci]
    print("\n三个对：均值 %.4f  极差 %.3f  SD %.3f" % (float(np.mean(pts)), spread, float(np.std(pts, ddof=1))))
    print("合并不确定带：%.3f–%.3f（宽 %.3f）" % (band[0], band[1], band[1] - band[0]))
    dev = [abs(r["auc"] - r["plans248"]) for r in rows if r["plans248"] == r["plans248"]]
    u1 = bool(dev) and max(dev) <= 0.01
    u2 = spread <= 0.03 and max(width) <= 0.05
    u3 = spread > 0.05
    print("判据：U1 复现(≤0.01)=%s（最大偏差 %.3f） | U2 带窄=%s | U3 带宽=%s"
          % (u1, max(dev) if dev else float("nan"), u2, u3))
    print("分档线口径：**%.3f（区间 %.3f–%.3f，基于 3 个作者对）**"
          % (float(np.mean(pts)), band[0], band[1]))
    OUT.write_text(json.dumps({"rows": rows, "mean": float(np.mean(pts)), "spread": spread,
                               "sd": float(np.std(pts, ddof=1)), "band": band,
                               "criteria": {"U1": u1, "U2": bool(u2), "U3": bool(u3)},
                               "note": "plans/287；统计量=两池合并半拆 AUC；作者对仅 3 个，SD 自由度=2"},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
