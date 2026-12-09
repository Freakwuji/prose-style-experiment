# -*- coding: utf-8 -*-
"""`plans/674`：筛选（人类 25–75 分位篇幅窗）能不能消掉 `len` 的判别力；再叠 `M9` 看还剩哪一轴。

用法：python -X utf8 code/qa_len_select.py <tag>
只报读数，不打印正文。
"""
import json
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS       # noqa: E402
import cohesion as CO           # noqa: E402
import gen_pool_n19 as G        # noqa: E402
from cue_detect import cue_c3   # noqa: E402
import qa_m9_shift as M9        # noqa: E402

TAG = sys.argv[1] if len(sys.argv) > 1 else "a_w1_fin"


def feats(t):
    n = G.CJK(t)
    ss = [s for s in CO.split_sents(t) if s.strip()]
    L = [G.CJK(s) for s in ss] or [0]
    m = sum(L) / len(L) or 1.0
    cv = (st.pstdev(L) if len(L) > 1 else 0.0) / m
    nz = len(t) or 1
    return dict(sent_cv=cv, len=float(n),
                punct=1000.0 * sum(1 for ch in t if ch in "，。！？；：、") / nz,
                ascii=1000.0 * sum(1 for ch in t if ord(ch) < 128) / nz,
                c3=float(cue_c3(t)[0]), o3c=float(BS.feat(t)["O3c"]))


def auc(mach, hum):
    tot = 0.0
    for a in mach:
        for b in hum:
            tot += 1.0 if a > b else (0.5 if a == b else 0.0)
    return tot / (len(mach) * len(hum))


def load(tag):
    d = os.path.join(ROOT, "results", "pool_n19", tag)
    return [open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
            for f in sorted(os.listdir(d)) if re.match(r"s.*c.*\.md$", f)]


def sep_table(machF, humF, keys, label):
    h = {k: [f[k] for f in humF] for k in keys}
    out = {}
    print("  [%s] n=%d" % (label, len(machF)))
    for k in keys:
        m = [f[k] for f in machF]
        if len(set(m)) == 1:
            out[k] = (0.5, 0.5)
            print("    %-8s 常数 ⇒ 分离度 0.500" % k)
            continue
        a = auc(m, h[k])
        s = max(a, 1 - a)
        out[k] = (round(a, 3), round(s, 3))
        print("    %-8s AUC %.3f ｜分离度 %.3f" % (k, a, s))
    best = max(out.items(), key=lambda kv: kv[1][1])
    print("    → 六轴最大分离度 %.3f（%s）" % (best[1][1], best[0]))
    return out


def main() -> int:
    keys = ["sent_cv", "len", "punct", "ascii", "c3", "o3c"]
    hum = [feats(t) for t in load("a_human_pub_3a")]
    lens = sorted(f["len"] for f in hum)
    L25 = lens[int(.25 * (len(lens) - 1))]
    L75 = lens[int(.75 * (len(lens) - 1))]
    print("人类篇幅窗 [%.0f, %.0f]（中位 %.0f，n=%d）" % (L25, L75, st.median(lens), len(lens)))
    src = load(TAG)
    F0 = [feats(t) for t in src]
    print("%s 术前六轴：" % TAG)
    base = sep_table(F0, hum, keys, "术前全批")
    keep = [(t, f) for t, f in zip(src, F0) if L25 <= f["len"] <= L75]
    print("  窗内保留 %d/%d" % (len(keep), len(F0)))
    sel = sep_table([f for _, f in keep], hum, keys, "术前筛")
    after = []
    okc = 0
    for t, _ in keep:
        t2, used, hit, ok, blocks, gc = M9.run(t)
        after.append(feats(t2))
        okc += ok
    print("  窗内稿经 M9：仍严格 %d/%d" % (okc, len(after)))
    post = sep_table(after, hum, keys, "M9 + 筛")
    p = os.path.join(ROOT, "results", "qa_lensel_%s.json" % TAG)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(dict(tag=TAG, window=[L25, L75], n=len(F0), kept=len(keep),
                       base={k: v for k, v in base.items()},
                       sel={k: v for k, v in sel.items()},
                       post={k: v for k, v in post.items()}), fh, ensure_ascii=False, indent=1)
    print("→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
