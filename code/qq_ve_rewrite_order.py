# -*- coding: utf-8 -*-
"""`plans/991` 修正版：**顺序很关键**——R1 补主语先把 `ci` 拉向人锚，再用 R3 收尾压 `Bc`。

`plans/989` 把 `ci` 的上升记成「代价」（交换比 6.71），但 `ci` = **句首代词率**，
人类 **77.48** ＞ AI **72.55** ⇒ **AI 本来就偏少，`ci` 上升是朝人锚走，不是代价**（只有超过 77.48 才是代价）。
方向纠正后，两条路线的真实分工是：

  - **R1**：同时动两轴——`Bc` ↓、`ci` ↑（`ci` 先到锚，`Bc` 后到）；
  - **R3**：只动 `Bc`，`ci` 不动 ⇒ 在 `ci` 已到锚之后用它收尾最划算。

所以正确顺序是 **先 R1、后 R3**（先 R3 会把 R1 要用的 V 小句合并掉，`ci` 就拉不起来了——
上一版 `qq_ve_rewrite_combo.py` 正是先 R3，实测 R1 剂量加到 0.30 也只把 `ci` 抬到 72.94）。

    python -X utf8 code/qq_ve_rewrite_order.py [--docs 400]
输出 `results/qq_ve_rewrite_order.json`。0 calls。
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

from band_twoside import feat                       # noqa: E402
from qq_ve_rewrite import rewrite                   # noqa: E402
from qq_ve_rewrite_r23 import rewrite_r3, metrics   # noqa: E402

OUT = os.path.join(ROOT, "results", "qq_ve_rewrite_order.json")
POOL = os.path.join(ROOT, "results", "pool_n19")
FEAT = os.path.join(ROOT, "results", "qa_arm_features.json")
HUMAN = {"bc": 3.491, "ci": 77.48, "comma": 56.40, "clause": 9.75}
VARIANTS = (("orig", None), ("R1_0.35", ("r1", 0.35)), ("R1_0.25+r3_0.39", ("r1+r3", 0.25)),
            ("R1_0.15+r3_0.39", ("r1+r3", 0.15)), ("r3_0.39", ("r3", 0.39)),
            ("R1_0.25", ("r1", 0.25)))
SEED = 20261211


def sample(n):
    arms = sorted(json.load(open(FEAT, encoding="utf-8"))["arms"])
    per = max(1, n // max(1, len(arms)))
    out = []
    for a in arms:
        out += sorted(glob.glob(os.path.join(POOL, a, "s*c*.md")))[:per]
    return out[:n]


def apply(t, kind, dose, i):
    if kind is None:
        return t
    if kind == "r1":
        return rewrite(t, fallback="skip", dose=dose, rnd=random.Random(SEED + i))[0]
    if kind == "r3":
        return rewrite_r3(t, dose=dose, rnd=random.Random(SEED + i))[0]
    a = rewrite(t, fallback="skip", dose=dose, rnd=random.Random(SEED + i))[0]
    return rewrite_r3(a, dose=0.39, rnd=random.Random(SEED + 99 + i))[0]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", type=int, default=400)
    a = ap.parse_args()
    paths = sample(a.docs)
    print("样本 %d 篇；人类基线 Bc %.2f / ci %.2f / 逗号 %.2f / 小句长 %.2f\n"
          % (len(paths), HUMAN["bc"], HUMAN["ci"], HUMAN["comma"], HUMAN["clause"]))
    res = {k: [] for k, _ in VARIANTS}
    for i, p in enumerate(paths):
        t = open(p, encoding="utf-8-sig").read()
        for k, spec in VARIANTS:
            tx = apply(t, spec[0] if spec else None, spec[1] if spec else 0.0, i)
            f = feat(tx)
            m = metrics(tx)
            res[k].append({"bc": f["Bc"], "ci": f["ci"], "comma": m["comma_per_1k"],
                           "clause": m["clause_len"], "c2": f["C2"], "o3c": f["O3c"]})
            print("  %-16s %-18s Bc %5.2f  ci %6.2f" % (k, os.path.basename(p)[:18], f["Bc"], f["ci"])) if i < 0 else None
    out = {"schema": "qq_ve_rewrite_order/1",
           "note": "M3c（plans/991）：顺序对照（R1 先 / R3 先 / 单独）；ci 方向朝人锚",
           "n_docs": len(paths), "human_baseline": HUMAN, "rows": {}}
    print("%-17s ｜ Bc（人 3.49）｜ ci（人 77.48）｜ 逗号（人 56.40）｜ 小句长（人 9.75）｜ 两轴进带"
          % "变体")
    for k, _ in VARIANTS:
        v = res[k]
        row = {key: round(st.fmean([x[key] for x in v]), 3) for key in v[0]}
        row["bc_off"] = round(row["bc"] - HUMAN["bc"], 3)
        row["ci_off"] = round(row["ci"] - HUMAN["ci"], 3)
        row["in_band_2axis"] = abs(row["bc_off"]) <= 0.35 and abs(row["ci_off"]) <= 4.0
        out["rows"][k] = row
        print("%-17s ｜ %5.2f（%+5.2f）｜ %6.2f（%+6.2f）｜ %5.2f（%+5.2f）｜ %4.2f（%+4.2f）｜ %s"
              % (k, row["bc"], row["bc_off"], row["ci"], row["ci_off"],
                 row["comma"], row["comma"] - HUMAN["comma"], row["clause"], row["clause"] - HUMAN["clause"],
                 "✅" if row["in_band_2axis"] else "—"))
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
