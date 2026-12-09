# -*- coding: utf-8 -*-
"""`plans/813`：σ² 的双向分解（臂 × index）——材料效应 / 臂效应 / 残差。**0 calls**。"""
from __future__ import annotations

import json
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G           # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
SKIP = re.compile(r"_c3$|_rs$|_rs_c3$|k\d+$|kB$|_rew$|^a_human")

res = {}
for sc in (1, 2, 3, 4):
    pref = "s%dc" % sc
    block = ["%s%s" % (pref, str(i).zfill(2)) for i in range(1, 121)]
    M, tags = [], []
    for tag in sorted(os.listdir(POOL)):
        d = os.path.join(POOL, tag)
        if not tag.startswith("a_") or not os.path.isdir(d) or SKIP.search(tag):
            continue
        if not all(os.path.exists(os.path.join(d, i + ".md")) for i in block):
            continue
        row = []
        for i in block:
            with open(os.path.join(d, i + ".md"), encoding="utf-8-sig") as fh:
                row.append(G.CJK(fh.read().strip()))
        M.append(row)
        tags.append(tag)
    R, C = len(M), len(block)
    grand = st.mean([x for row in M for x in row])
    arm_mu = [st.mean(row) for row in M]
    idx_mu = [st.mean([M[r][c] for r in range(R)]) for c in range(C)]
    ss_tot = sum((M[r][c] - grand) ** 2 for r in range(R) for c in range(C))
    ss_arm = C * sum((m - grand) ** 2 for m in arm_mu)
    ss_idx = R * sum((m - grand) ** 2 for m in idx_mu)
    ss_res = max(0.0, ss_tot - ss_arm - ss_idx)
    sd_arm = (ss_arm / (R - 1) / C) ** 0.5
    sd_idx = (ss_idx / (C - 1) / R) ** 0.5
    sd_res = (ss_res / ((R - 1) * (C - 1))) ** 0.5
    print("场景 %d：%d 臂 × %d index ⇒ grand μ=%.1f σ_total=%.1f" %
          (sc, R, C, grand, st.pstdev([x for row in M for x in row])))
    print("   臂效应（提示词）%5.1f%%  sd≈%5.1f ｜材料效应（index）%5.1f%%  sd≈%5.1f ｜残差 %5.1f%%  sd≈%5.1f"
          % (100 * ss_arm / ss_tot, sd_arm, 100 * ss_idx / ss_tot, sd_idx,
             100 * ss_res / ss_tot, sd_res))
    print("   臂 μ 的极差：%.0f–%.0f（跨度 %.0f 字）" % (min(arm_mu), max(arm_mu), max(arm_mu) - min(arm_mu)))
    print()
    res["s%d" % sc] = dict(n_arm=R, n_idx=C, grand=round(grand, 1),
                           frac_arm=round(ss_arm / ss_tot, 4), frac_idx=round(ss_idx / ss_tot, 4),
                           frac_res=round(ss_res / ss_tot, 4),
                           sd_arm=round(sd_arm, 1), sd_idx=round(sd_idx, 1), sd_res=round(sd_res, 1),
                           arm_span=[round(min(arm_mu), 1), round(max(arm_mu), 1)])

json.dump(res, open(os.path.join(ROOT, "results", "qa_var_decomp.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_var_decomp.json")
