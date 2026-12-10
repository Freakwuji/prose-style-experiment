# -*- coding: utf-8 -*-
"""`plans/994` 诊断：**为什么 `a_p28_s4_d4_chk` 有 94.5% 的次数被判成真人，而 `a_p18_s3_nodense` 只有 32%？**

`plans/988` 的 M1 判定批给出一个远比 `Bc` 大的量级关系：**臂间识破率跨度 0.055–0.680（62.5pp）**，
而同一臂内把 `Bc` 从 5.15 压到 3.32 只动了 ≤3.5pp。所以下一个问题不是"怎么调轴"，
而是"**判官到底在看什么**"。

本工具把两个极端臂的稿子逐项量一遍——不做判定、0 calls——找出**可测量的差异**：
长度、对话比、段落数、句数、标点构成、重复度、`O3c`/`S1`/`C2`/`Bc`/`ci` 七轴、以及"冒号/破折号/省略号"等版式记号。

    python -X utf8 code/qq_judge_arm_diag.py
输出 `results/qq_judge_arm_diag.json`。0 calls。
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

from band_twoside import feat                 # noqa: E402
from qq_ve_rewrite_r23 import metrics         # noqa: E402

TEXTS = os.path.join(ROOT, "results", "qq_ve_judge_texts.json")
HUMAN_DIR = os.path.join(ROOT, "results", "pool_n19", "a_human_pub_3a")
OUT = os.path.join(ROOT, "results", "qq_judge_arm_diag.json")
CJK = re.compile(r"[\u4e00-\u9fff]")


def diag(t: str) -> dict:
    f = feat(t)
    m = metrics(t)
    n = max(len(CJK.findall(t)), 1)
    dlg = len(re.findall(r"[「“][^」”]{2,}[」”]", t))
    paras = [p for p in re.split(r"\n\s*\n", t) if CJK.search(p)]
    sents = [s for s in re.split(r"[。！？…]+", t) if CJK.search(s)]
    # 重复度：4-gram 重复率（越高越像复读机）
    grams = [t[i:i + 4] for i in range(0, len(t) - 4) if CJK.search(t[i:i + 4])]
    rep = 1.0 - len(set(grams)) / max(len(grams), 1)
    return {"len": f["len"], "paras": len(paras), "sents": len(sents),
            "dialogue_clauses": dlg, "dialogue_per_1k": round(1000.0 * dlg / n, 1),
            "comma_per_1k": round(m["comma_per_1k"], 1), "clause_len": round(m["clause_len"], 2),
            "sent_len": round(m["sent_len"], 2),
            "colon_per_1k": round(1000.0 * t.count("：") / n, 1),
            "dash_per_1k": round(1000.0 * (t.count("——") + t.count("—")) / n, 1),
            "ellipsis_per_1k": round(1000.0 * t.count("…") / n, 1),
            "quote_per_1k": round(1000.0 * (t.count("“") + t.count("”")) / n, 1),
            "repetition": round(rep, 3),
            "O3c": round(f["O3c"], 1), "O3": round(f["O3"], 1), "S1": round(f["S1"], 1),
            "C2": round(f["C2"], 1), "C": round(f["C"], 2), "Bc": round(f["Bc"], 2), "ci": round(f["ci"], 1)}


def main() -> int:
    d = json.loads(open(TEXTS, encoding="utf-8").read())
    arms = list(d["arm_stats"])
    rows = {}
    for name in arms:
        txs = [v["orig"] for k, v in d["texts"].items() if k.startswith(name + "|")]
        rows[name] = [diag(t) for t in txs]
    hrows = [diag(open(p, encoding="utf-8-sig").read())
             for p in sorted(glob.glob(os.path.join(HUMAN_DIR, "s1c*.md")))]
    keys = [k for k in rows[arms[0]][0] if k not in ("len",)]
    out = {"schema": "qq_judge_arm_diag/1",
           "note": "M7（plans/994）：判别极端臂的可测量差异；人类列来自 a_human_pub_3a(n=300)",
           "acc": {"a_p28_s4_d4_chk": 0.055, "a_p17_s2_nodense": 0.385, "a_p19_c1_nodense": 0.500,
                   "a_p21_s1_nd": 0.600, "a_p18_s3_null": 0.635, "a_p18_s3_nodense": 0.680},
           "rows": {}, "human": {k: round(st.fmean([h[k] for h in hrows]), 2) for k in keys}}
    head = "%-22s %5s ｜" % ("臂", "识破") + "".join(" %-8s" % k[:8] for k in keys)
    print(head)
    print("-" * (len(head) + 4))
    for name in arms:
        acc = out["acc"].get(name)
        row = {k: round(st.fmean([x[k] for x in rows[name]]), 2) for k in keys}
        out["rows"][name] = {"acc": acc, **row}
        print("%-22s %5s ｜" % (name, "%.3f" % acc if acc is not None else "-")
              + "".join(" %-8.2f" % row[k] for k in keys))
    print("%-22s %5s ｜" % ("人类(300)", "-") + "".join(" %-8.2f" % out["human"][k] for k in keys))
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
