# -*- coding: utf-8 -*-
"""给定生成目录，算 v5 成品的 问叹比 / 套话密度 / ∧（`plans/869` 读数）。"""
import json
import os
import re
import statistics as st
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD          # noqa: E402
from qa_v5_lexical import feats   # noqa: E402
from qa_o3merge import gates      # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
sc = int(sys.argv[1]) if len(sys.argv) > 1 else 2
sfx = sys.argv[2] if len(sys.argv) > 2 else "tone"
tg = int(sys.argv[3]) if len(sys.argv) > 3 else 950
d = os.path.join(POOL, "a_s%d_sent%d%s" % (sc, tg, sfx))
pref = "s%dc" % sc
rows = []
for f in sorted(os.listdir(d)):
    m = re.match(r"%s(\d+)_r1\.md$" % pref, f)
    if not m:
        continue
    i = int(m.group(1))
    p2 = os.path.join(d, "%s%02d_r2.md" % (pref, i))
    src = p2 if (os.path.exists(p2) and os.path.getsize(p2) > 100) else os.path.join(d, f)
    raw = open(src, encoding="utf-8-sig").read().strip()
    if not raw:
        continue
    t = AD.pipe(raw)
    ft = feats(t)
    g = gates(t)
    ft["sw"] = 1.0 if g["sw"] else 0.0
    ft["win"] = 1.0 if g["win"] else 0.0
    ft["band"] = 1.0 if g["band"] else 0.0
    rows.append(ft)
n = len(rows)
out = {k: round(st.mean([r[k] for r in rows]), 5) for k in rows[0]}
out["n"] = n
print("s%d %s(tg%d) n=%d 问叹比=%.4f 套话密度=%.4f TTR=%.4f 句首重复=%.4f ∧=%.1f%% 落窗=%.1f%% O3c带=%.1f%%" %
      (sc, sfx, tg, n, out["qe"], out["cliche"], out["TTR_chars"], out["head_share"],
       100 * out["sw"], 100 * out["win"], 100 * out["band"]))
json.dump(out, open(os.path.join(ROOT, "results", "qa_tone_s%d_%s.json" % (sc, sfx)), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_tone_s%d_%s.json" % (sc, sfx))
