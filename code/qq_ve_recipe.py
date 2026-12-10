# -*- coding: utf-8 -*-
"""`plans/992` 成品率：**R4(0.37) + R3(0.39) 双路配方**在七轴联合带上的命中率。

背景（`plans/991`/`992`）：
  - `ci`（句首代词率）人锚 77.48，AI 70.59 ⇒ R4「状语后移」（**不加字**，只把被状语挡住的代词提到小句首）
    剂量 0.37 恰好到锚；
  - `Bc` 人锚 3.49，AI 4.47 ⇒ R3「逗号合并」剂量 0.39 恰好到锚；
  - 两者**互不干扰**（R4 不动 Bc/逗号/句长，R3 不动 ci）。

本工具在同一批 AI 稿上跑配方，并用 `band_twoside.two_side`（七轴 `[0.7,1.4]×人类中位`）
算**联合进带率**，同时给出逐轴比值，看是"少轴差一点"还是"多轴同时进"。

    python -X utf8 code/qq_ve_recipe.py [--docs 300]
输出 `results/qq_ve_recipe.json`。0 calls。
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

from band_twoside import feat, two_side        # noqa: E402
from qq_ve_rewrite_r23 import rewrite_r3       # noqa: E402
from qq_ve_rewrite_r4 import rewrite_r4        # noqa: E402

OUT = os.path.join(ROOT, "results", "qq_ve_recipe.json")
POOL = os.path.join(ROOT, "results", "pool_n19")
FEAT = os.path.join(ROOT, "results", "qa_arm_features.json")
HUMAN_DIR = os.path.join(POOL, "a_human_pub_3a")
AXES = ("O3c", "O3", "S1", "C2", "C", "Bc", "ci")
DOSE_R4, DOSE_R3 = 0.18, 0.55   # 中位口径到锚剂量（plans/993）
SEED = 20261211


def sample(n):
    arms = sorted(json.load(open(FEAT, encoding="utf-8"))["arms"])
    per = max(1, n // max(1, len(arms)))
    out = []
    for a in arms:
        out += sorted(glob.glob(os.path.join(POOL, a, "s*c*.md")))[:per]
    return out[:n]


def human_medians():
    fs = [feat(open(p, encoding="utf-8-sig").read())
          for p in sorted(glob.glob(os.path.join(HUMAN_DIR, "s1c*.md")))]
    fs = [f for f in fs if f["len"] >= 600]
    return {k: round(st.median([f[k] for f in fs]), 2) for k in AXES}, len(fs)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", type=int, default=300)
    a = ap.parse_args()
    med, nh = human_medians()
    paths = sample(a.docs)
    print("人类中位（n=%d）：%s\n" % (nh, " ｜ ".join("%s %.2f" % (k, med[k]) for k in AXES)))
    var = {"orig": [], "R4": [], "R3": [], "R4+R3": [], "R4+R3_hi": []}
    for i, p in enumerate(paths):
        t = open(p, encoding="utf-8-sig").read()
        r4 = rewrite_r4(t, dose=DOSE_R4, rnd=random.Random(SEED + i))[0]
        r3 = rewrite_r3(t, dose=DOSE_R3, rnd=random.Random(SEED + 3 + i))[0]
        both = rewrite_r3(r4, dose=DOSE_R3, rnd=random.Random(SEED + 3 + i))[0]
        r4b = rewrite_r4(t, dose=0.30, rnd=random.Random(SEED + i))[0]
        both_hi = rewrite_r3(r4b, dose=0.70, rnd=random.Random(SEED + 3 + i))[0]
        for k, tx in (("orig", t), ("R4", r4), ("R3", r3), ("R4+R3", both), ("R4+R3_hi", both_hi)):
            f = feat(tx)
            var[k].append(f)

    out = {"schema": "qq_ve_recipe/1",
           "note": "M5（plans/992）：R4(0.37)+R3(0.39) 配方；人类中位实测自 a_human_pub_3a(n=%d)" % nh,
           "human_medians": med, "n_docs": len(paths), "dose": {"r4": DOSE_R4, "r3": DOSE_R3},
           "rows": {}}
    head = "%-9s ｜" % "变体" + "".join(" %-7s" % k for k in AXES) + " ｜ 联合进带"
    print(head)
    print("-" * len(head))
    for k, fs in var.items():
        row = {ax: round(st.fmean([f[ax] for f in fs]), 2) for ax in AXES}
        row["median"] = {ax: round(st.median([f[ax] for f in fs]), 2) for ax in AXES}
        row["median_ratio"] = {ax: (round(row["median"][ax] / med[ax], 3) if med[ax] else None) for ax in AXES}
        row["two_side_hit_pct"] = round(100.0 * sum(two_side(f) for f in fs) / len(fs), 1)
        row["ratio"] = {ax: round(row[ax] / med[ax], 3) if med[ax] else None for ax in AXES}
        out["rows"][k] = row
        print("%-9s ｜" % k + "".join(" %7.2f" % row[ax] for ax in AXES)
              + " ｜ %5.1f%%（%d/%d）" % (row["two_side_hit_pct"], round(row["two_side_hit_pct"] * len(fs) / 100), len(fs)))
    print("\n逐轴**中位**比值（人类=1.00，带 = [0.70,1.40]）：")
    for k, fs in var.items():
        r = out["rows"][k]["median_ratio"]
        print("  %-9s ｜" % k + "".join(" %-8s" % ("%.2f%s" % (r[ax], "" if 0.7 <= r[ax] <= 1.4 else "✗")) for ax in AXES))
    print("\n中位数：")
    for k, fs in var.items():
        m = out["rows"][k]["median"]
        print("  %-9s ｜" % k + "".join(" %-7s" % m[ax] for ax in AXES))
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
