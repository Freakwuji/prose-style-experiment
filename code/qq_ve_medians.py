# -*- coding: utf-8 -*-
"""`plans/993` 用**中位**重定标：`plans/985/989/991/992` 的剂量全都对错了锚。

发现（2026-12-11 01:00，自查）：`docs/人类带定义.md` 的人类侧一律用 **中位**（表里 O3c median 42.45），
但我在 985/989/991/992 里把人类**均值**当成了人锚——

| 量 | 均值（我之前用的） | **中位（框架口径）** |
|---|---|---|
| 人类 `Bc` | 3.49 | **2.66** |
| 人类 `ci` | 77.48 | **72.73** |
| 人类 逗号/千字 | 56.40 | 待算 |
| 人类 小句长 | 9.75 | 待算 |

均值被少数高 `Bc` 稿拉高（`Bc` 分布右偏）⇒ 按均值算出来的"到锚剂量"**整体偏大**。
本工具在**中位口径**下重扫剂量-反应，给出正确的剂量表。

    python -X utf8 code/qq_ve_medians.py [--docs 300]
输出 `results/qq_ve_medians.json`。0 calls。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import random
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from band_twoside import feat                   # noqa: E402
from qq_ve_rewrite_r23 import rewrite_r3, metrics  # noqa: E402
from qq_ve_rewrite_r4 import rewrite_r4         # noqa: E402

OUT = os.path.join(ROOT, "results", "qq_ve_medians.json")
POOL = os.path.join(ROOT, "results", "pool_n19")
FEAT = os.path.join(ROOT, "results", "qa_arm_features.json")
HUMAN_DIR = os.path.join(POOL, "a_human_pub_3a")
DOSES = (0.0, 0.10, 0.20, 0.30, 0.39, 0.50, 0.70, 1.00)
SEED = 20261211


def sample(n):
    arms = sorted(json.load(open(FEAT, encoding="utf-8"))["arms"])
    per = max(1, n // max(1, len(arms)))
    out = []
    for a in arms:
        out += sorted(glob.glob(os.path.join(POOL, a, "s*c*.md")))[:per]
    return out[:n]


def human_med():
    fs, ms = [], []
    for p in sorted(glob.glob(os.path.join(HUMAN_DIR, "s1c*.md"))):
        t = open(p, encoding="utf-8-sig").read()
        f = feat(t)
        if f["len"] < 600:
            continue
        fs.append(f)
        ms.append(metrics(t))
    return ({"Bc": round(st.median([f["Bc"] for f in fs]), 3),
             "ci": round(st.median([f["ci"] for f in fs]), 3),
             "comma": round(st.median([m["comma_per_1k"] for m in ms]), 2),
             "clause": round(st.median([m["clause_len"] for m in ms]), 2),
             "O3c": round(st.median([f["O3c"] for f in fs]), 2),
             "S1": round(st.median([f["S1"] for f in fs]), 2),
             "C2": round(st.median([f["C2"] for f in fs]), 2),
             "C": round(st.median([f["C"] for f in fs]), 2),
             "O3": round(st.median([f["O3"] for f in fs]), 1)}, len(fs))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", type=int, default=300)
    a = ap.parse_args()
    hm, nh = human_med()
    paths = sample(a.docs)
    print("人类中位（n=%d）：Bc %.2f ｜ ci %.2f ｜ 逗号 %.2f ｜ 小句长 %.2f\n"
          % (nh, hm["Bc"], hm["ci"], hm["comma"], hm["clause"]))
    texts = [open(p, encoding="utf-8-sig").read() for p in paths]
    rows = {}
    for name in ("R3", "R4"):
        for d in DOSES:
            key = "%s_%.2f" % (name, d)
            bs, cs, ms_ = [], [], []
            for i, t in enumerate(texts):
                rnd = random.Random(SEED + i)
                if d == 0.0:
                    tx = t
                elif name == "R3":
                    tx = rewrite_r3(t, dose=d, rnd=rnd)[0]
                else:
                    tx = rewrite_r4(t, dose=d, rnd=rnd)[0]
                f = feat(tx)
                bs.append(f["Bc"])
                cs.append(f["ci"])
                ms_.append(metrics(tx)["comma_per_1k"])
            rows[key] = {"Bc_med": round(st.median(bs), 3), "ci_med": round(st.median(cs), 3),
                         "comma_med": round(st.median(ms_), 2)}
            print("%-9s ｜ Bc 中位 %5.2f ｜ ci 中位 %6.2f ｜ 逗号 %5.2f" % (key, rows[key]["Bc_med"], rows[key]["ci_med"], rows[key]["comma_med"]))
    out = {"schema": "qq_ve_medians/1",
           "note": "M6（plans/993）：中位口径的剂量-反应；人类中位实测自 a_human_pub_3a(n=%d)" % nh,
           "human_medians": hm, "n_docs": len(texts), "rows": rows}
    # 到锚剂量（中位线性内插）
    def anchor_dose(name, axis, target):
        x = [d for d in DOSES]
        y = [rows["%s_%.2f" % (name, d)]["%s_med" % axis] for d in DOSES]
        for i in range(1, len(x)):
            if (y[i - 1] - target) * (y[i] - target) <= 0 and y[i] != y[i - 1]:
                return round(x[i - 1] + (target - y[i - 1]) / (y[i] - y[i - 1]) * (x[i] - x[i - 1]), 3)
        return None
    out["anchor_dose"] = {"R3_Bc": anchor_dose("R3", "Bc", hm["Bc"]),
                          "R4_ci": anchor_dose("R4", "ci", hm["ci"])}
    print("\n到锚剂量（中位口径）：R3 → Bc %.2f 需 %.2f ｜ R4 → ci %.2f 需 %.2f"
          % (hm["Bc"], out["anchor_dose"]["R3_Bc"] or float("nan"), hm["ci"], out["anchor_dose"]["R4_ci"] or float("nan")))
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    print("✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
