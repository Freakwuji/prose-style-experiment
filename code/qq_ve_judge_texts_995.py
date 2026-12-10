# -*- coding: utf-8 -*-
"""`plans/995` 材料：同一批 6 臂 × 20 篇，三个条件——`orig` / `r5`（短句化 0.70）/ `flat`（只删空行）。

`flat` 是**版式线索的对照**：人类窗是单块无空行，AI 稿 8–10 段（`plans/994` §五-2）。
`r5` 是**机制检验**：在长小句内部插一个逗号，把中位小句长 9.50 压到 9.05（人类中位 9.29），
**一个字都不增删**。

    python -X utf8 code/qq_ve_judge_texts_995.py
输出 `results/qq_ve_judge_texts_995.json`。0 calls。
"""
from __future__ import annotations

import glob
import json
import os
import random
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from qq_ve_r5 import rewrite_r5            # noqa: E402
from band_twoside import feat              # noqa: E402
from qq_ve_rewrite_r23 import metrics      # noqa: E402

OUT = os.path.join(ROOT, "results", "qq_ve_judge_texts_995.json")
SRC = os.path.join(ROOT, "results", "qq_ve_judge_texts.json")
DOSE_R5 = 0.70
SEED = 20261211


def flat(t: str) -> str:
    """只删段落分隔，一个字不改。"""
    return re.sub(r"\n\s*\n", "\n", t).replace("\n", "")


def main() -> int:
    d = json.loads(open(SRC, encoding="utf-8").read())
    arms = list(d["arm_stats"])
    texts, stats = {}, {}
    for name in arms:
        rows = [(k, v) for k, v in d["texts"].items() if k.startswith(name + "|")]
        cl = {"orig": [], "r5": [], "flat": []}
        for k, v in rows:
            i = int(k.split("|")[1])
            t = v["orig"]
            r5, nt, nr = rewrite_r5(t, dose=DOSE_R5, rnd=random.Random(SEED + i))
            conds = {"orig": t, "r5": r5, "flat": flat(t)}
            for c, tx in conds.items():
                f = feat(tx)
                m = metrics(tx)
                cl[c].append((m["clause_len"], m["comma_per_1k"], f["Bc"], f["ci"]))
            texts[k] = {"orig": t, "r5": r5, "flat": conds["flat"],
                        "r5_rewrite_rate_pct": round(100.0 * nr / nt, 1) if nt else 0.0}
        stats[name] = {c: {"clause_len": round(st.fmean([x[0] for x in cl[c]]), 2),
                           "comma": round(st.fmean([x[1] for x in cl[c]]), 2),
                           "Bc": round(st.fmean([x[2] for x in cl[c]]), 2),
                           "ci": round(st.fmean([x[3] for x in cl[c]]), 1)} for c in cl}
        print("%-22s ｜ orig 小句长 %.2f ｜ r5 %.2f ｜ flat %.2f（Bc orig %.2f / r5 %.2f / flat %.2f）"
              % (name, stats[name]["orig"]["clause_len"], stats[name]["r5"]["clause_len"],
                 stats[name]["flat"]["clause_len"], stats[name]["orig"]["Bc"],
                 stats[name]["r5"]["Bc"], stats[name]["flat"]["Bc"]))
    res = {"schema": "qq_ve_judge_texts_995/1",
           "note": "P995 材料：三条件（orig / r5 短句化 0.70 / flat 只删空行），6 臂 × 20 篇",
           "dose_r5": DOSE_R5, "nitem": d["nitem"], "arm_stats": stats,
           "n_texts": len(texts), "texts": texts}
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print("\n合计 %d 条 × 3 条件 ✔ 已写 %s" % (len(texts), OUT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
