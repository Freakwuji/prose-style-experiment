# -*- coding: utf-8 -*-
"""`plans/990` M1b 的材料：R3 逗号合并（剂量 0.39）：从现有 98 臂语料里取 **6 臂 × 20 篇**，做 V→E 改写，形成同文对照对。

为什么不用 P161 的 `simoff` 文本（v1 试过）：那批稿的 `Bc` 只有 **3.56/千字**，已经在人类值 3.49 附近，
改写只把 `Bc` 压到 3.16（Δ −0.40）——**仪器侧几乎没有可改善的余量，判官侧就无从检验**。

v2 改为**按族取 `Bc` 最高的臂**（每族一臂）＋ 两臂取靠近全体中位的「典型臂」，共 6 臂 × 20 篇：
  条件 `orig` = 原稿，`ve` = R1 补主语改写（`fallback=skip`、`dose=1.0`，即 `plans/985` 实测的那一档，
  全体 9 786 篇上改写率 53.6%、`Bc` 4.55→3.07）。

    python -X utf8 code/qq_ve_judge_texts.py
输出 `results/qq_ve_judge_texts.json`。只读语料、0 calls。
"""
from __future__ import annotations

import glob
import json
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from qq_ve_rewrite import bc_rate      # noqa: E402
from qq_ve_rewrite_r23 import rewrite_r3, metrics  # noqa: E402
import defect_axes as D                          # noqa: E402

_CJK = re.compile(r"[\u4e00-\u9fff]")


def hz(t):
    return len(_CJK.findall(t))

SRC_BC = os.path.join(ROOT, "results", "qq_bc_attr.json")
POOL = os.path.join(ROOT, "results", "pool_n19")
OUT = os.path.join(ROOT, "results", "qq_ve_judge_texts_r3.json")
NITEM = 20
DOSE_R3 = 0.72   # 让仪器端点与 R1 批一致（Bc 5.15 → ~3.3），两批只差"路线"
FAM = ("s1", "s2", "s3", "s4")


def pick_arms():
    d = json.load(open(SRC_BC, encoding="utf-8"))["arms"]
    rows = [x for x in d if x.get("n", 0) >= 100]
    chosen, why = [], {}
    for f in FAM:
        cand = [x for x in rows if re.search(r"_(%s)(?:_|$)" % f, x["arm"])]
        if not cand:
            continue
        top = max(cand, key=lambda x: x["bc_mean"])
        chosen.append(top["arm"])
        why[top["arm"]] = "族 %s 的 Bc 最高臂（%.2f）" % (f, top["bc_mean"])
    med = st.median([x["bc_mean"] for x in rows])
    rest = sorted([x for x in rows if x["arm"] not in chosen], key=lambda x: abs(x["bc_mean"] - med))
    for x in rest[:2]:
        chosen.append(x["arm"])
        why[x["arm"]] = "靠近全体中位 %.2f 的典型臂（%.2f）" % (med, x["bc_mean"])
    return chosen, why, med


def main() -> int:
    arms, why, med = pick_arms()
    texts, stats, rates, b0s, b1s = {}, {}, [], [], []
    for name in arms:
        ps = sorted(glob.glob(os.path.join(POOL, name, "s*c*.md")))
        keep = []
        for p in ps:
            t = open(p, encoding="utf-8-sig").read()
            if 600 <= hz(t) <= 900:
                keep.append((p, t))
            if len(keep) >= NITEM:
                break
        if len(keep) < NITEM:
            print("!! %s 只找到 %d 篇合规文本，跳过" % (name, len(keep)))
            continue
        ab0, ab1, ar = [], [], []
        for i, (p, t) in enumerate(keep):
            import random as _r
            _rnd = _r.Random(1000 + i)
            ve, nt, nr = rewrite_r3(t, dose=DOSE_R3, rnd=_rnd)
            v0, _, _ = bc_rate(t)
            v1, _, _ = bc_rate(ve)
            key = "%s|%02d" % (name, i)
            texts[key] = {"orig": t, "r3": ve, "v_targets": nt, "rewritten": nr,
                          "rewrite_rate_pct": round(100.0 * nr / nt, 1) if nt else 0.0,
                          "bc_orig": round(v0, 3), "bc_ve": round(v1, 3), "src": os.path.basename(p)}
            ab0.append(v0)
            ab1.append(v1)
            if nt:
                ar.append(100.0 * nr / nt)
            rates.append(100.0 * nr / nt if nt else 0.0)
            b0s.append(v0)
            b1s.append(v1)
        stats[name] = {"why": why[name], "n": len(keep),
                       "bc_orig": round(st.fmean(ab0), 2), "bc_ve": round(st.fmean(ab1), 2),
                       "rewrite_rate_pct": round(st.fmean(ar), 1) if ar else 0.0}
        print("%-24s n=%2d ｜ %-38s ｜ 改写率 %5.1f%% ｜ Bc %.2f → %.2f"
              % (name, len(keep), why[name][:38], stats[name]["rewrite_rate_pct"],
                 stats[name]["bc_orig"], stats[name]["bc_ve"]))

    res = {"schema": "qq_ve_judge_texts_r3/1",
           "note": "M1b（plans/990）材料：6 臂 × 20 篇，原稿 vs R3 逗号合并改写（剂量 0.72，仪器端点对齐 M1 的 Bc≈3.3）", "dose_r3": DOSE_R3,
           "dose": 1.0, "fallback": "skip", "nitem": NITEM,
           "arm_stats": stats, "median_bc_all_arms": round(med, 2),
           "n_texts": len(texts),
           "rewrite_rate_mean_pct": round(st.fmean(rates), 1) if rates else 0.0,
           "bc_before_mean": round(st.fmean(b0s), 3), "bc_after_mean": round(st.fmean(b1s), 3),
           "texts": texts}
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print("\n合计 %d 条 ｜ 平均改写率 %.1f%% ｜ Bc %.2f → %.2f（Δ %+.2f）"
          % (len(texts), res["rewrite_rate_mean_pct"], res["bc_before_mean"], res["bc_after_mean"],
             res["bc_after_mean"] - res["bc_before_mean"]))
    print("✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
