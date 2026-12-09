# -*- coding: utf-8 -*-
"""`plans/857`：**按篇自适应** —— 首轮 950，修剪后仍 <764 的篇再扩写 1 次。只对需要的篇发调用。

用法：python -X utf8 code/qa_adaptive.py [--scene 3] [--sfx t950] [--workers 2]
结果：results/qa_adaptive_s<scene>.json；扩写稿写回同目录 `<x>_r2.md`
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G              # noqa: E402
from qa_c3fix import fix as c3fix     # noqa: E402
from qa_o3merge import gates, merge   # noqa: E402
from qa_trim import trim              # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN = (764, 809)
WIDEN = (
    "下面这篇短文是「%s」场景的草稿。请**保持原意、原叙述顺序与语感**，把它扩写到 "
    "**830 字左右**：只把已有的动作、环境、心理写得更具体，**不要新增情节或人物**。"
    "只输出修改后的正文。\n\n"
)


CAP = [44]


def pipe(raw: str) -> str:
    t, _, _ = merge(raw, CAP[0])
    t, _, _ = c3fix(t)
    return trim(t)


def binom_two_sided(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=3)
    ap.add_argument("--sfx", default="t950")
    ap.add_argument("--tg", type=int, default=950)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--cap", type=int, default=44)
    a = ap.parse_args()
    CAP[0] = a.cap

    d = os.path.join(POOL, "a_s%d_sent%d%s" % (a.scene, a.tg, a.sfx))
    pref = "s%dc" % a.scene
    brief = G.brief(a.scene)
    items = []
    for f in sorted(os.listdir(d)):
        m = re.match(r"%s(\d+)_r1\.md$" % pref, f)
        if not m:
            continue
        i = int(m.group(1))
        raw = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
        if raw:
            items.append((i, raw))

    base_sw, ad_sw = [], []
    trig = fixed = calls = 0
    for i, raw in items:
        t0 = pipe(raw)
        g0 = gates(t0)
        base_sw.append(1.0 if g0["sw"] else 0.0)
        if g0["win"] or g0["n"] >= WIN[0]:
            ad_sw.append(1.0 if g0["sw"] else 0.0)
            continue
        # 需要扩写
        trig += 1
        f2 = os.path.join(d, "%s%02d_r2.md" % (pref, i))
        if os.path.exists(f2) and os.path.getsize(f2) > 100:
            txt = open(f2, encoding="utf-8-sig").read().strip()
        else:
            txt = ""
            for k in range(3):
                try:
                    out, _ = G._call(WIDEN % brief + t0, 0, min_len=500)
                    txt = (out or "").strip()
                    calls += 1
                    break
                except Exception as e:      # 429 等
                    print("  ! 第 %d 篇调用失败：%s" % (i, type(e).__name__))
                    import time
                    time.sleep(70)
            if txt:
                open(f2, "w", encoding="utf-8").write(txt)
        if not txt:
            ad_sw.append(0.0)
            continue
        t1 = pipe(txt)
        g1 = gates(t1)
        if g1["win"] and g1["n"] >= WIN[0]:
            fixed += 1
        ad_sw.append(1.0 if g1["sw"] else 0.0)

    n = len(items)
    pa, pb = sum(base_sw) / n, sum(ad_sw) / n
    b_only = sum(1 for x, y in zip(base_sw, ad_sw) if x and not y)
    c_only = sum(1 for x, y in zip(base_sw, ad_sw) if y and not x)
    p = binom_two_sided(b_only, c_only)
    mde = 2.8 * math.sqrt(pa * (1 - pa) / n + pb * (1 - pb) / n)
    print("场景 %d  n=%d" % (a.scene, n))
    print("  ∧ 纯%d = %.1f%%  自适应 = %.1f%%  Δ = %+.1fpp" %
          (a.tg, 100 * pa, 100 * pb, 100 * (pb - pa)))
    print("  触发扩写 %d 篇、扩写后落窗 %d 篇（%.1f%%）、新调用 %d 次 ⇒ %.2f calls/篇" %
          (trig, fixed, (100 * fixed / trig) if trig else 0, calls, calls / n))
    print("  b_only=%d  c_only=%d  精确 p=%.4f  MDE≈%.1fpp" % (b_only, c_only, p, 100 * mde))
    json.dump(dict(n=n, tg=a.tg, base=round(pa, 4), adaptive=round(pb, 4),
                   delta=round(pb - pa, 4), trig=trig, fixed=fixed,
                   calls=calls, calls_per=(calls / n), b_only=b_only, c_only=c_only,
                   p=round(p, 5), mde=round(mde, 4)),
              open(os.path.join(ROOT, "results", "qa_adaptive_s%d_cap%d.json" % (a.scene, a.cap)), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("→ results/qa_adaptive_s%d_cap%d.json" % (a.scene, a.cap))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
