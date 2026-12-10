# -*- coding: utf-8 -*-
"""`plans/991` M3b：**R3 + R1 组合**——两条路线补的是不同的轴，能不能同时把人锚对齐？

关键事实（`code/check_rounds.py::ci_rate` 的定义）：`ci` = **以他/她/它开头的小句占比**（每千分句）。
人类 **77.48**，AI **72.55** ⇒ **AI 的句首代词率本来就偏低**。
所以：
  - **R3（逗号合并）**：压 `Bc`，**不加代词** ⇒ `ci` 不动（仍偏低 4.9）；
  - **R1（补主语）**：**就是加句首代词** ⇒ `ci` 上升（方向朝人类，过量才会过冲）。
两条合起来才可能同时落 `Bc` 3.49 与 `ci` 77.48。

本工具在 800 篇上扫 R1 的剂量（R3 固定 0.39），看哪一档能两边同时进带。

    python -X utf8 code/qq_ve_rewrite_combo.py [--docs 800]
输出 `results/qq_ve_rewrite_combo.json`。0 calls。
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
from qq_ve_rewrite import bc_rate, rewrite          # noqa: E402
from qq_ve_rewrite_r23 import rewrite_r3, metrics   # noqa: E402

OUT = os.path.join(ROOT, "results", "qq_ve_rewrite_combo.json")
POOL = os.path.join(ROOT, "results", "pool_n19")
FEAT = os.path.join(ROOT, "results", "qa_arm_features.json")
HUMAN = os.path.join(POOL, "a_human_pub_3a")
DOSE_R3 = 0.39
DOSE_R1 = (0.0, 0.10, 0.20, 0.30)
SEED = 20261211
BASE = {"bc": 3.491, "ci": 77.48, "comma": 56.40, "clause": 9.75}


def sample(n):
    arms = sorted(json.load(open(FEAT, encoding="utf-8"))["arms"])
    per = max(1, n // max(1, len(arms)))
    out = []
    for a in arms:
        out += sorted(glob.glob(os.path.join(POOL, a, "s*c*.md")))[:per]
    return out[:n]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", type=int, default=800)
    a = ap.parse_args()
    paths = sample(a.docs)
    print("样本 %d 篇；R3 剂量 %.2f；R1 剂量扫 %s\n" % (len(paths), DOSE_R3, list(DOSE_R1)))

    res = {("r3_%.2f_r1_%.2f" % (DOSE_R3, d)): [] for d in DOSE_R1}
    for i, p in enumerate(paths):
        t = open(p, encoding="utf-8-sig").read()
        t3, _, _ = rewrite_r3(t, dose=DOSE_R3, rnd=random.Random(SEED + i))
        for d in DOSE_R1:
            if d == 0.0:
                tx = t3
            else:
                tx, _, _, _ = rewrite(t3, fallback="skip", dose=d, rnd=random.Random(SEED + 7 * i + int(d * 100)))
            f = feat(tx)
            m = metrics(tx)
            res["r3_%.2f_r1_%.2f" % (DOSE_R3, d)].append(
                {"bc": f["Bc"], "ci": f["ci"], "comma": m["comma_per_1k"], "clause": m["clause_len"],
                 "o3c": f["O3c"], "s1": f["S1"], "c2": f["C2"], "c3": f["C3"]})

    out = {"schema": "qq_ve_rewrite_combo/1",
           "note": "M3b（plans/991）：R3 固定 0.39 + R1 剂量扫描；人类基线 bc 3.491 / ci 77.48 / comma 56.40 / clause 9.75",
           "n_docs": len(paths), "human_baseline": BASE, "rows": {}}
    print("%-16s ｜ Bc（人 3.49）｜ ci（人 77.48）｜ 逗号（人 56.40）｜ 小句长（人 9.75）" % "组合")
    for k, v in res.items():
        row = {key: round(st.fmean([x[key] for x in v]), 3) for key in v[0]}
        out["rows"][k] = row
        print("%-16s ｜ %5.2f（%+5.2f）｜ %6.2f（%+6.2f）｜ %5.2f（%+5.2f）｜ %4.2f（%+4.2f）"
              % (k, row["bc"], row["bc"] - BASE["bc"], row["ci"], row["ci"] - BASE["ci"],
                 row["comma"], row["comma"] - BASE["comma"], row["clause"], row["clause"] - BASE["clause"]))
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
