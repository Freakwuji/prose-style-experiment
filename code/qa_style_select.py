# -*- coding: utf-8 -*-
"""`plans/875`：择优能否补「语体」——四批同索引候选上模拟 k=1..4。**0 calls**

用法：python -X utf8 code/qa_style_select.py
输出：results/qa_style_select_s2.json
"""
from __future__ import annotations

import itertools
import json
import os
import re
import statistics as st
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD                 # noqa: E402
from qa_o3merge import gates             # noqa: E402
import importlib.util                    # noqa: E402
spec = importlib.util.spec_from_file_location("lex", os.path.join(ROOT, "code", "qa_v5_lexical.py"))
lex = importlib.util.module_from_spec(spec)
sys.modules["lex"] = lex
spec.loader.exec_module(lex)             # 会重算一次 lexcial 表（幂等）
feats = lex.feats

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
BATCHES = {"t950": 950, "tone": 950, "forb": 950, "hd2": 950}
IDX = list(range(21, 81))


def load(sfx: str, i: int):
    d = os.path.join(POOL, "a_s2_sent950%s" % sfx)
    f1 = os.path.join(d, "s2c%02d_r1.md" % i)
    f2 = os.path.join(d, "s2c%02d_r2.md" % i)
    src = f2 if (os.path.exists(f2) and os.path.getsize(f2) > 100) else f1
    if not os.path.exists(src):
        return None
    raw = open(src, encoding="utf-8-sig").read().strip()
    if not raw:
        return None
    t = AD.pipe(raw)
    ft = feats(t)
    g = gates(t)
    ft["sw"] = 1.0 if g["sw"] else 0.0
    return ft


cand = {}
for sfx in BATCHES:
    cand[sfx] = {i: load(sfx, i) for i in IDX}
cand = {k: {i: v for i, v in d.items() if v} for k, d in cand.items()}


def summarise(rows):
    if not rows:
        return {}
    keys = ("qe", "head_share", "cliche", "TTR_chars", "sw")
    return {k: round(st.mean([r[k] for r in rows]), 4) for k in keys} | {"n": len(rows)}


RES = {"k1": {}, "k2": {}, "k3": {}, "k4": {}, "head_best": {}, "gate_first": {}}
for sfx in BATCHES:
    rows = [cand[sfx][i] for i in IDX if i in cand[sfx]]
    RES["k1"][sfx] = summarise(rows)

# 按 qe 择优
picked = {1: Counter(), 2: Counter(), 3: Counter(), 4: Counter()}
agg = {1: [], 2: [], 3: [], 4: []}
for k in (2, 3, 4):
    combos = list(itertools.combinations(BATCHES.keys(), k))
    per_combo = []
    for combo in combos:
        sel = []
        for i in IDX:
            opts = [(sfx, cand[sfx][i]) for sfx in combo if i in cand[sfx]]
            if not opts:
                continue
            sfx, ft = max(opts, key=lambda x: x[1]["qe"])
            sel.append(ft)
            picked[k][sfx] += 1
        per_combo.append(summarise(sel))
    # 对组合取均值
    keys = per_combo[0].keys()
    RES["k%d" % k] = {kk: round(st.mean([c[kk] for c in per_combo]), 4) for kk in keys}

# 按 head_share 最小择优（k=4）
sel = [min([cand[s][i] for s in BATCHES if i in cand[s]], key=lambda r: r["head_share"]) for i in IDX]
RES["head_best"] = summarise(sel)

# 先 ∧ 后 qe（k=4）
sel2 = []
for i in IDX:
    opts = [cand[s][i] for s in BATCHES if i in cand[s]]
    ok = [r for r in opts if r["sw"] > 0] or opts
    sel2.append(max(ok, key=lambda r: r["qe"]))
RES["gate_first"] = summarise(sel2)

print("== k=1 各批 ==")
for sfx, v in RES["k1"].items():
    print("  %-6s qe=%.4f head=%.4f cliche=%.3f TTR=%.4f ∧=%.1f%%" %
          (sfx, v["qe"], v["head_share"], v["cliche"], v["TTR_chars"], 100 * v["sw"]))
for k in (2, 3, 4):
    v = RES["k%d" % k]
    print("== 按 qe 择优 k=%d == qe=%.4f head=%.4f cliche=%.3f TTR=%.4f ∧=%.1f%%" %
          (k, v["qe"], v["head_share"], v["cliche"], v["TTR_chars"], 100 * v["sw"]))
print("== 按 head 最小 k=4 == qe=%.4f head=%.4f cliche=%.3f TTR=%.4f ∧=%.1f%%" %
      (RES["head_best"]["qe"], RES["head_best"]["head_share"], RES["head_best"]["cliche"],
       RES["head_best"]["TTR_chars"], 100 * RES["head_best"]["sw"]))
print("== 先∧后qe k=4 == qe=%.4f head=%.4f cliche=%.3f TTR=%.4f ∧=%.1f%%" %
      (RES["gate_first"]["qe"], RES["gate_first"]["head_share"], RES["gate_first"]["cliche"],
       RES["gate_first"]["TTR_chars"], 100 * RES["gate_first"]["sw"]))
print("被选中批次分布（k=4）:", dict(picked[4]))
RES["picked_k4"] = {k: int(v) for k, v in picked[4].items()}
json.dump(RES, open(os.path.join(ROOT, "results", "qa_style_select_s2.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_style_select_s2.json")
