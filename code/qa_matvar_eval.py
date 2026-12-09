# -*- coding: utf-8 -*-
"""`plans/895`：新材料（同场景换题）在 v7 管道下的读数。0 calls（只做管道，不做扩写）。"""
import json
import os
import re
import statistics as st
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD          # noqa: E402
import qa_v5_lexical as LEX       # noqa: E402
import band_twoside as BS         # noqa: E402

AD.CAP[0] = 60
import argparse
_ap = argparse.ArgumentParser(); _ap.add_argument("--tag", default="a_mat2_p1"); _ap.add_argument("--n", type=int, default=30); _a = _ap.parse_args()
D = os.path.join(ROOT, "results", "pool_n19", _a.tag)
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)

rows = []
for k in range(1, _a.n + 1):
    f = os.path.join(D, "m%02d.md" % k)
    f2 = os.path.join(D, "m%02d_r2.md" % k)
    if os.path.exists(f2) and os.path.getsize(f2) > 100:
        f = f2
    if not os.path.exists(f):
        continue
    raw = open(f, encoding="utf-8-sig").read().strip()
    if not raw:
        continue
    t = AD.pipe(raw)
    n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
    fc = BS.feat(t)
    o3 = fc["O3c"]
    c3 = fc["C3"] == 0
    lg = GATE[0] <= n <= GATE[1]
    ib = BAND[0] <= o3 <= BAND[1]
    win = WIN[0] <= n <= WIN[1]
    lx = LEX.feats(t)
    rows.append(dict(k=k, n=n, o3=round(o3, 2), c3=int(c3), o3band=int(ib), win=int(win),
                     sw=int(lg and ib and c3), cliche=round(lx["cliche"], 4),
                     head=round(lx["head_share"], 4), qe=round(lx["qe"], 4),
                     ttr=round(lx["TTR_chars"], 4)))

n = len(rows)
mean = lambda key: round(st.mean(r[key] for r in rows), 4)
pct = lambda key: round(100 * sum(r[key] for r in rows) / n, 1)
print("n=%d 汉字μ=%.1f | 套话 %.4f | 句首重复 %.4f | 问叹比 %.4f | TTR %.4f" %
      (n, mean("n"), mean("cliche"), mean("head"), mean("qe"), mean("ttr")))
print("C3=0 %.1f%% | O3c带 %.1f%% | 落窗 %.1f%% | ∧ %.1f%% | 太短(<764) %.1f%%" %
      (pct("c3"), pct("o3band"), pct("win"), pct("sw"),
       100 * sum(1 for r in rows if r["n"] < WIN[0]) / n))
# Wilson 95% CI for ∧
p = sum(r["sw"] for r in rows) / n
z = 1.96
den = 1 + z * z / n
ctr = (p + z * z / (2 * n)) / den
half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / den
print("∧ Wilson 95%% CI = [%.1f%%, %.1f%%]" % (100 * (ctr - half), 100 * (ctr + half)))
json.dump(dict(rows=rows, summary=dict(
    n=n, cliche=mean("cliche"), head=mean("head"), qe=mean("qe"),
    win=pct("win"), c3=pct("c3"), o3band=pct("o3band"), sw=pct("sw"),
    ci=[round(100 * (ctr - half), 1), round(100 * (ctr + half), 1)])),
    open(os.path.join(ROOT, "results", "qa_matvar_%s.json" % _a.tag), "w", encoding="utf-8"),
    ensure_ascii=False, indent=1)
print("→ results/qa_matvar_%s.json" % _a.tag)
