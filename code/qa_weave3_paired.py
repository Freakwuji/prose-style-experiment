# -*- coding: utf-8 -*-
"""`plans/688`：`weave3` 的**逐篇配对**效应（`a_plen2_c3 → a_plen3_w3`，n=30，重写 27）。

0 calls。只报读数，不打印正文。
"""
import json
import math
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS       # noqa: E402
import gen_pool_n19 as G        # noqa: E402
from cue_detect import cue_c3   # noqa: E402

BAND = (39.13, 78.26)
A, B = "a_plen2_c3", "a_plen3_w3"


def load(tag):
    d = os.path.join(ROOT, "results", "pool_n19", tag)
    out = {}
    for f in sorted(os.listdir(d)):
        if not re.match(r"s.*c.*\.md$", f):
            continue
        t = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
        out[f] = dict(o3c=float(BS.feat(t)["O3c"]), len=float(G.CJK(t)),
                      c3=float(cue_c3(t)[0]), text=t)
    return out


def main() -> int:
    a, b = load(A), load(B)
    names = sorted(set(a) & set(b))
    d_o3, d_len, d_c3 = [], [], []
    changed = []
    for n in names:
        if a[n]["text"] == b[n]["text"]:
            continue
        changed.append(n)
        d_o3.append(b[n]["o3c"] - a[n]["o3c"])
        d_len.append(b[n]["len"] - a[n]["len"])
        d_c3.append(b[n]["c3"] - a[n]["c3"])
    k = len(d_o3)
    band_a = sum(1 for n in names if BAND[0] <= a[n]["o3c"] <= BAND[1]) / len(names)
    band_b = sum(1 for n in names if BAND[0] <= b[n]["o3c"] <= BAND[1]) / len(names)
    mo = st.mean(d_o3)
    so = st.pstdev(d_o3)
    se = so / math.sqrt(k)
    mde = 2.8 * so / math.sqrt(k)
    tcrit = 2.056  # df = 26, 95%
    ci = (mo - tcrit * se, mo + tcrit * se)
    big = sum(1 for x in d_o3 if abs(x) >= 6.7)
    up = sum(1 for x in d_o3 if x > 0)
    print("逐篇配对：%d 篇被重写 / %d 篇（%d 篇逐字不动）" % (k, len(names), len(names) - k))
    print("  ΔO3c：均值 %+.2f ｜SD %.2f ｜95%%CI [%+.2f, %+.2f] ｜配对 MDE %.2f"
          % (mo, so, ci[0], ci[1], mde))
    print("  方向：上升 %d 篇 / 下降 %d 篇 ｜|Δ| ≥ 6.7 的 %d 篇" % (up, k - up, big))
    print("  Δlen：均值 %+.1f 字（SD %.1f）｜ΔC3：均值 %+.2f"
          % (st.mean(d_len), st.pstdev(d_len), st.mean(d_c3)))
    print("  带内率：%.1f%% → %.1f%%（%+.1fpp）" % (100 * band_a, 100 * band_b, 100 * (band_b - band_a)))
    out = dict(k=k, n=len(names), do3_mean=round(mo, 3), do3_sd=round(so, 3),
               ci=[round(ci[0], 3), round(ci[1], 3)], mde=round(mde, 3),
               up=up, big=big, dlen=round(st.mean(d_len), 1), dc3=round(st.mean(d_c3), 3),
               band=[round(band_a, 4), round(band_b, 4)])
    p = os.path.join(ROOT, "results", "qa_weave3_paired.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print("→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
