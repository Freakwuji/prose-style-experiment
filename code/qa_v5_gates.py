# -*- coding: utf-8 -*-
"""自适应臂（任意 cap）的完整门指标：落窗 / C3=0 / O3c 带 / ∧。"""
import json
import os
import re
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD          # noqa: E402
from qa_o3merge import gates      # noqa: E402

CAP = int(sys.argv[1]) if len(sys.argv) > 1 else 60
AD.CAP[0] = CAP
POOL = os.path.join(ROOT, "results", "pool_n19")
out = {}
for sc in (1, 2, 3, 4):
    d = os.path.join(POOL, "a_s%d_sent950t950" % sc)
    pref = "s%dc" % sc
    n = win = c3 = band = sw = 0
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
        g = gates(AD.pipe(raw))
        n += 1
        win += g["win"]
        c3 += g["c3"]
        band += g["band"]
        sw += g["sw"]
    print("s%d cap%d n=%d 落窗=%.1f%% C3=0=%.1f%% O3c带=%.1f%% ∧=%.1f%%" %
          (sc, CAP, n, 100 * win / n, 100 * c3 / n, 100 * band / n, 100 * sw / n))
    out["s%d" % sc] = dict(n=n, win=round(win / n, 4), c3zero=round(c3 / n, 4),
                           band=round(band / n, 4), sw=round(sw / n, 4))
json.dump(out, open(os.path.join(ROOT, "results", "qa_v5_cap%d_gates.json" % CAP), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_v5_cap%d_gates.json" % CAP)
