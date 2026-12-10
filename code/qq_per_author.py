# -*- coding: utf-8 -*-
"""`plans/986` N3：**人类侧逐作者**的 `C3` 分型与 `Bc` 分型（0 calls）。

为什么补这一张表：`plans/981`/`982` 的人类读数都是三作者**加权汇总**，而
`plans/651` 已记录干净稿率 王 69.0% / 何夕 78.0% / 韩松 88.0% —— 作者间波动达 19pp。
「人类带」要能定死，必须先知道这个带**在每个人身上长什么样**。

口径与 981/982 **逐字相同**（同一 `cue_c3`、同一 `detect`），只是把 300 篇按作者切开：
  `s1c001–s1c100` 王晋康 ｜ `s1c101–s1c200` 何夕 ｜ `s1c201–s1c300` 韩松

    python -X utf8 code/qq_per_author.py
输出 `results/qq_per_author.json`。只读、0 calls、不改任何规则。
"""
from __future__ import annotations

import glob
import json
import os
import re
import statistics as st
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D          # noqa: E402
from cue_detect import cue_c3    # noqa: E402

OUT = os.path.join(ROOT, "results", "qq_per_author.json")
HUMAN_ARM = os.path.join(ROOT, "results", "pool_n19", "a_human_pub_3a")
EX_RE = re.compile(r"^(.*) ‖(\d+)‖ (.*)$")
BANDS = [(1, 100, "王晋康"), (101, 200, "何夕"), (201, 300, "韩松")]
END = ("了", "满", "完", "掉")


def author_of(path):
    m = re.search(r"s1c(\d+)\.md$", os.path.basename(path))
    if not m:
        return None
    k = int(m.group(1))
    for lo, hi, name in BANDS:
        if lo <= k <= hi:
            return name
    return None


def stat(text):
    n_c3, den, ex = cue_c3(text)
    ks, words = Counter(), []
    for e in ex:
        m = EX_RE.match(e)
        if not m:
            continue
        k = int(m.group(2))
        ks[k] += 1
        words.append(m.group(1)[-k:])
    r = D.detect(text)
    cjk = max(r["hanzi"], 1)
    types = Counter()
    for hc in r["hit"]["Bc"]:
        v = bool(hc) and hc[0] in D.VERBS_B
        e = bool(hc) and hc.endswith(END)
        types["V∩E" if (v and e) else ("V" if v else ("E" if e else "其他"))] += 1
    return {"c3": n_c3, "den": den, "cjk": cjk, "ks": ks, "words": words,
            "bc": r["n"]["Bc"], "bc_types": types,
            "bc_rate": 1000.0 * r["n"]["Bc"] / cjk, "c3_rate": 1000.0 * n_c3 / cjk}


def agg(rows):
    n = max(len(rows), 1)
    hit = [r for r in rows if r["c3"] > 0]
    only1 = [r for r in hit if max(r["ks"]) == 1]
    has2 = [r for r in hit if max(r["ks"]) >= 2]
    per_k = Counter()
    for r in rows:
        per_k.update(r["ks"])
    ktot = sum(per_k.values()) or 1
    bc_tot = Counter()
    for r in rows:
        bc_tot.update(r["bc_types"])
    bch = sum(bc_tot.values()) or 1
    return {
        "n_docs": len(rows),
        "c3_zero_pct": round(100.0 * sum(1 for r in rows if r["c3"] == 0) / n, 1),
        "c3_only_k1_pct": round(100.0 * len(only1) / n, 1),
        "c3_has_k2plus_pct": round(100.0 * len(has2) / n, 1),
        "c3_per_1k": round(1000.0 * sum(r["c3"] for r in rows) / max(sum(r["cjk"] for r in rows), 1), 3),
        "c3_k_share": {str(k): round(100.0 * v / ktot, 1) for k, v in sorted(per_k.items())},
        "bc_per_1k_mean": round(st.fmean([r["bc_rate"] for r in rows]), 3),
        "bc_per_1k_median": round(st.median([r["bc_rate"] for r in rows]), 3),
        "bc_type_share": {k: round(100.0 * v / bch, 1) for k, v in sorted(bc_tot.items())},
        "cjk_median": st.median([r["cjk"] for r in rows]),
    }


def main() -> int:
    by = {}
    for p in sorted(glob.glob(os.path.join(HUMAN_ARM, "s1c*.md"))):
        a = author_of(p)
        if not a:
            continue
        by.setdefault(a, []).append(stat(open(p, encoding="utf-8-sig").read()))

    res = {"schema": "qq_per_author/1",
           "note": "N3（plans/987）：人类侧逐作者的 C3/Bc 分型；口径与 plans/981、982 逐字相同。只读。",
           "bands": "s1c001-100 王晋康 ｜ s1c101-200 何夕 ｜ s1c201-300 韩松",
           "authors": {}}
    print("%-6s %4s ｜ C3=0 %5s ｜仅k1 %5s ｜含k≥2 %5s ｜C3/千字 %6s ｜ k 占比" % ("作者", "n", "", "", "", ""))
    for name in [b[2] for b in BANDS]:
        if name not in by:
            continue
        s = agg(by[name])
        res["authors"][name] = s
        print("%-6s %4d ｜ %5.1f%% ｜ %5.1f%% ｜ %5.1f%% ｜ %8.3f ｜ %s"
              % (name, s["n_docs"], s["c3_zero_pct"], s["c3_only_k1_pct"], s["c3_has_k2plus_pct"],
                 s["c3_per_1k"], s["c3_k_share"]))
    res["all"] = agg([r for v in by.values() for r in v])
    s = res["all"]
    print("%-6s %4d ｜ %5.1f%% ｜ %5.1f%% ｜ %5.1f%% ｜ %8.3f ｜ %s"
          % ("合计", s["n_docs"], s["c3_zero_pct"], s["c3_only_k1_pct"], s["c3_has_k2plus_pct"],
             s["c3_per_1k"], s["c3_k_share"]))

    print("\n%-6s ｜ Bc 均值/千字 ｜ 中位 ｜ 类型占比" % "作者")
    for name in [b[2] for b in BANDS]:
        if name not in res["authors"]:
            continue
        s = res["authors"][name]
        print("%-6s ｜ %10.3f ｜ %4.2f ｜ %s" % (name, s["bc_per_1k_mean"], s["bc_per_1k_median"], s["bc_type_share"]))
    s = res["all"]
    print("%-6s ｜ %10.3f ｜ %4.2f ｜ %s" % ("合计", s["bc_per_1k_mean"], s["bc_per_1k_median"], s["bc_type_share"]))

    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, indent=1, default=str) + "\n")
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
