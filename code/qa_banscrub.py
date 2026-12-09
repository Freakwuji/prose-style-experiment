# -*- coding: utf-8 -*-
"""`plans/903`：**窄修复**——套话残留集中在 2–3 个程度副词（微微/轻轻/缓缓/静静），
试「机械删词」：把这些冗余状语整词删掉，看套话能降多少、三门受不受损。0 calls。

用法：python -X utf8 code/qa_banscrub.py --tag a_mat2_p3 --n 20
"""
import argparse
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
import cue_detect                 # noqa: E402
from cohesion import split_sents  # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
DEL = ("微微", "轻轻", "缓缓", "静静")          # 冗余程度状语，整词删除
WIN = (764, 809)


def scrub(t):
    n0 = 0
    for w in DEL:
        n0 += t.count(w)
        t = t.replace(w, "")
    t = re.sub(r"[，]{2,}", "，", t)
    t = re.sub(r"^[，]", "", t)
    return t, n0


def report(tag, texts):
    rows = []
    for t in texts:
        t2, k = scrub(t)
        f1, f2 = BS.feat(t), BS.feat(t2)
        n1 = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
        n2 = len(re.sub(r"[^\u4e00-\u9fff]", "", t2))
        l1, l2 = LEX.feats(t), LEX.feats(t2)
        rows.append((k, l1["cliche"], l2["cliche"], f1["C3"] == 0, f2["C3"] == 0,
                     n1, n2, f2["O3c"], 39.13 <= f2["O3c"] <= 78.26))
    m = lambda i: st.mean(r[i] for r in rows)
    p = lambda i: 100 * st.mean(1.0 if r[i] else 0.0 for r in rows)
    print("%-8s 删词 %.2f/篇 | 套话 %.4f → %.4f（%.0f%%）| C3=0 %.1f → %.1f%% | "
          "汉字 %.1f → %.1f | 落窗 %s → %s | O3c带 %.1f%%" %
          (tag, m(0), m(1), m(2), 100 * (m(2) / m(1) if m(1) else 1),
           p(3), p(4), m(5), m(6),
           "100%" if all(WIN[0] <= r[5] <= WIN[1] for r in rows) else "部分",
           "%.1f%%" % p(8), p(8)))
    return dict(deleted=round(m(0), 2), cliche=(round(m(1), 4), round(m(2), 4)),
                c3=(round(p(3), 1), round(p(4), 1)), cjk=(round(m(5), 1), round(m(6), 1)),
                o3band=round(p(8), 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="a_mat2_p3")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--pref", default="m")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--suf", default="")
    a = ap.parse_args()
    d = os.path.join(POOL, a.tag)
    texts = []
    for k in range(a.start, a.start + a.n):
        f = os.path.join(d, "%s%02d%s.md" % (a.pref, k, a.suf))
        f2 = os.path.join(d, "%s%02d_r2.md" % (a.pref, k))
        src = f2 if (os.path.exists(f2) and os.path.getsize(f2) > 100) else f
        if not os.path.exists(src):
            continue
        raw = open(src, encoding="utf-8-sig").read().strip()
        if raw:
            texts.append(AD.pipe(raw))
    out = {a.tag: report(a.tag, texts)}
    json.dump(out, open(os.path.join(ROOT, "results", "qa_banscrub_%s.json" % a.tag), "w",
                        encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ results/qa_banscrub_%s.json" % a.tag)


if __name__ == "__main__":
    main()
