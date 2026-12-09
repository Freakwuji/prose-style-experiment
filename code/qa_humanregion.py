# -*- coding: utf-8 -*-
"""`plans/662`：**M7 句长重分配**——贪心合并相邻最短句（句号→逗号），每次合并都必须仍过三档严格门。

问：能不能用一次零成本手术把 `a_w1_fin`（cv 0.468 / 严格率 88.3%）搬进人类空地（cv ≥0.55 ∧ 严格）。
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

BAND = (39.13, 78.26)
TARGET_CV = 0.55
MAX_MERGE = 8
SENT_END = "。！？"
TAG = "a_w1_fin"


def sent_cv(t):
    ss = [s for s in CO.split_sents(t) if s.strip()]
    L = [G.CJK(s) for s in ss] or [0]
    m = sum(L) / len(L)
    sd = st.pstdev(L) if len(L) > 1 else 0.0
    return sd / m if m else 0.0


def strict_ok(t):
    n = G.CJK(t)
    if not (600 <= n <= 900):
        return False, n, None, None
    c3 = cue_c3(t)[0]
    o = BS.feat(t)["O3c"]
    return (c3 == 0 and BAND[0] <= o <= BAND[1]), n, c3, o


def merge_pairs(t):
    """返回所有可合并位置：把第 i 个句末标点换成「，」。用 split_sents 定位。"""
    ss = CO.split_sents(t)
    if len(ss) < 2:
        return []
    out = []
    for i in range(len(ss) - 1):
        a, b = ss[i], ss[i + 1]
        if not a.strip() or not b.strip():
            continue
        if a.rstrip()[-1:] in SENT_END:
            out.append((G.CJK(a) + G.CJK(b), i))
    out.sort()
    return out


def apply_merge(t, idx):
    ss = CO.split_sents(t)
    a, b = ss[idx], ss[idx + 1]
    merged = a.rstrip()[:-1] + "，" + b.lstrip()
    return "".join(ss[:idx]) + merged + "".join(ss[idx + 2:])


def run(t: str):
    """返回 (最终文本, 成功合并次数, 是否达标, 最终 cv, 最终严格)"""
    cv = sent_cv(t)
    if cv >= TARGET_CV:
        ok, _, _, _ = strict_ok(t)
        return t, 0, ok, cv, ok
    cur, used = t, 0
    for _ in range(MAX_MERGE):
        if sent_cv(cur) >= TARGET_CV:
            break
        done = False
        for _, idx in merge_pairs(cur):
            cand = apply_merge(cur, idx)
            ok, _, _, _ = strict_ok(cand)
            if ok and sent_cv(cand) > sent_cv(cur):
                cur = cand
                used += 1
                done = True
                break
        if not done:
            break
    cv2 = sent_cv(cur)
    ok2, _, _, _ = strict_ok(cur)
    return cur, used, ok2 and cv2 >= TARGET_CV, cv2, ok2


def main() -> int:
    d = os.path.join(ROOT, "results", "pool_n19", TAG)
    fs = sorted(f for f in os.listdir(d) if f.endswith(".md") and not f.startswith("."))
    rows = []
    for f in fs:
        t = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
        cv0 = sent_cv(t)
        ok0, _, _, _ = strict_ok(t)
        t2, used, hit, cv2, ok2 = run(t)
        rows.append(dict(f=f, cv0=cv0, strict0=ok0, used=used, hit=hit, cv2=cv2, strict2=ok2))
    n = len(rows)
    hit = sum(1 for r in rows if r["hit"])
    print("%s n=%d ｜初始 cv 中位 %.3f、严格率 %.1f%%" % (TAG, n, st.median(r["cv0"] for r in rows),
                                                    100 * sum(r["strict0"] for r in rows) / n))
    print("**搬进人类空地（cv ≥%.2f 且仍严格）：%d/%d = %.1f%%**" % (TARGET_CV, hit, n, 100 * hit / n))
    h = [r for r in rows if r["hit"]]
    if h:
        print("成功稿：cv 中位 %.3f（%.3f→%.3f）、合并次数中位 %.1f（范围 %d–%d）、最终严格率 %.1f%%"
              % (st.median(r["cv2"] for r in h), st.median(r["cv0"] for r in h), st.median(r["cv2"] for r in h),
                 st.median(r["used"] for r in h), min(r["used"] for r in h), max(r["used"] for r in h),
                 100 * sum(r["strict2"] for r in h) / len(h)))
    fail = [r for r in rows if not r["hit"]]
    print("未搬入 %d 篇：其中最终 cv <%.2f 的 %d 篇、被门挡住的 %d 篇"
          % (len(fail), TARGET_CV, sum(1 for r in fail if r["cv2"] < TARGET_CV), sum(1 for r in fail if not r["strict2"])))
    if fail:
        print("  未搬入的 cv2 中位 %.3f、合并次数中位 %.1f" % (st.median(r["cv2"] for r in fail),
                                                     st.median(r["used"] for r in fail)))
    p = os.path.join(ROOT, "results", "qa_humanregion.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(dict(tag=TAG, n=n, hit=hit, rate=hit / n,
                       rows=[{k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows]),
                  fh, ensure_ascii=False, indent=1)
    print("→ %s" % os.path.relpath(p, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
