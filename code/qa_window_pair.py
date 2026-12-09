# -*- coding: utf-8 -*-
"""`plans/692`：**把长度条件化**——人/机都只取 764–809 的稿，比 `O3c`。

0 calls。只报统计量，绝不打印正文。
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

WIN = (764, 809)
BAND = (39.13, 78.26)
HUMAN = ["a_human_pub_3a"]
MACH = ["a_lenctl", "a_len780", "a_lockin"]


def rows(tags):
    out = []
    for tag in tags:
        d = os.path.join(ROOT, "results", "pool_n19", tag)
        for f in sorted(os.listdir(d)):
            if not re.match(r"s.*c.*\.md$", f):
                continue
            t = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
            n = G.CJK(t)
            out.append(dict(tag=tag, file=f, len=n, o3c=float(BS.feat(t)["O3c"]),
                            c3=float(cue_c3(t)[0])))
    return out


def summarize(items, name):
    k = len(items)
    if not k:
        print("  %s：窗内 0 篇" % name)
        return None
    o = [x["o3c"] for x in items]
    band = sum(1 for x in items if BAND[0] <= x["o3c"] <= BAND[1]) / k
    c3z = sum(1 for x in items if x["c3"] == 0) / k
    strict = sum(1 for x in items if BAND[0] <= x["o3c"] <= BAND[1] and x["c3"] == 0) / k
    se = st.pstdev(o) / math.sqrt(k)
    print("  %-6s 窗内 n=%3d ｜O3c 中位 %5.1f（SD %4.1f，SE %.1f）｜带内 %5.1f%% ｜C3=0 %5.1f%% ｜严格率 %5.1f%%"
          % (name, k, st.median(o), st.pstdev(o), se, 100 * band, 100 * c3z, 100 * strict))
    return dict(n=k, o3c_med=round(st.median(o), 2), o3c_sd=round(st.pstdev(o), 2),
                se=round(se, 2), band=round(band, 3), c3=round(c3z, 3), strict=round(strict, 3))


def main() -> int:
    h = [x for x in rows(HUMAN) if WIN[0] <= x["len"] <= WIN[1]]
    m = [x for x in rows(MACH) if WIN[0] <= x["len"] <= WIN[1]]
    print("窗口 764–809（人类篇幅 IQR）")
    hs = summarize(h, "人类")
    ms = summarize(m, "机器")
    if hs and ms:
        d = hs["o3c_med"] - ms["o3c_med"]
        print("  Δ中位（人类 − 机器）= %+.1f O3c 点（MDE 参照 6.7）" % d)
        out = dict(human=hs, machine=ms, delta_med=round(d, 2))
        p = os.path.join(ROOT, "results", "qa_window_pair.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
        print("→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
