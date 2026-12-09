# -*- coding: utf-8 -*-
"""`plans/877` 附：可数化语气指令的**遵守率**——每篇含问/叹结尾句数。"""
import json
import os
import re
import statistics as st
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD          # noqa: E402
from cohesion import split_sents  # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
BATCH = {"t950": "a_s2_sent950t950", "qm2": "a_s2_sent950qm2", "tone": "a_s2_sent950tone"}
out = {}
for sfx, d in BATCH.items():
    dd = os.path.join(POOL, d)
    cnts, rates = [], []
    for i in range(21, 81):
        f1 = os.path.join(dd, "s2c%02d_r1.md" % i)
        f2 = os.path.join(dd, "s2c%02d_r2.md" % i)
        src = f2 if (os.path.exists(f2) and os.path.getsize(f2) > 100) else f1
        if not os.path.exists(src):
            continue
        raw = open(src, encoding="utf-8-sig").read().strip()
        if not raw:
            continue
        t = AD.pipe(raw)
        ss = [s for s in split_sents(t) if re.search(r"[\u4e00-\u9fff]", s)]
        n_q = sum(1 for s in ss if s.rstrip()[-1:] in "？！" or "？" in s or "！" in s)
        cnts.append(n_q)
        rates.append(n_q / len(ss) if ss else 0.0)
    out[sfx] = dict(n=len(cnts), mean_q=round(st.mean(cnts), 2), sd_q=round(st.pstdev(cnts), 2),
                    ge2=round(100 * sum(1 for c in cnts if c >= 2) / len(cnts), 1),
                    ge1=round(100 * sum(1 for c in cnts if c >= 1) / len(cnts), 1),
                    zero=round(100 * sum(1 for c in cnts if c == 0) / len(cnts), 1),
                    rate_mean=round(st.mean(rates), 4))
    print("%-5s n=%d 含问叹句数 μ=%.2f sd=%.2f | ≥2 句: %.1f%% | ≥1 句: %.1f%% | 0 句: %.1f%%" %
          (sfx, len(cnts), st.mean(cnts), st.pstdev(cnts), out[sfx]["ge2"], out[sfx]["ge1"], out[sfx]["zero"]))
json.dump(out, open(os.path.join(ROOT, "results", "qa_qm2_compliance.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_qm2_compliance.json")
