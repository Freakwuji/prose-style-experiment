# -*- coding: utf-8 -*-
"""`plans/948` 附表（0 calls）：**同一口径下 `_r2`（无禁词）vs `_r2c`（禁词880）全池配对对照**。

只对**落在扩写工序范围内的同一批篇**（`pipe(base)` < 764）做配对，两侧都走 `delivery()`（`A584`）。
另附「SD 是否随均值等比放大」的检验：若 SD ≈ a·μ，则**相对** MDE 与 n 无关 ⇒ 加样本不如压均值。

用法：python -X utf8 code/qa_widen_pool946b.py
"""
from __future__ import annotations

import json
import math
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD              # noqa: E402
from qa_widen_ban939 import delivery  # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
HUM = 3.0113
CELLS = ["a_mat2_p1", "a_m2_p1m2", "a_m2_p1m3", "a_mat2_p2", "a_m2_p2m2",
         "a_m2_p2m3", "a_mat2_p3", "a_m2_p3m2", "a_m2_p3m3"]


def rd(p):
    return open(p, encoding="utf-8-sig").read().strip()


def in_scope(f1):
    return os.path.exists(f1) and os.path.getsize(f1) > 200 and len(AD.pipe(rd(f1))) < 764


print("=" * 108)
print("一、全池配对：同篇 `_r2` → `_r2c`（同口径 delivery），配对 MDE = 2.8·SD_diff/√n")
print("=" * 108)
print("%-12s %4s %9s %9s %9s %9s | %8s %8s | %7s %7s" %
      ("格", "n", "_r2套话", "_r2c套话", "Δ套话", "配对MDE", "Δ∧pp", "Δ汉字", "短_r2", "短_r2c"))
pool_d, pool_w, pool_l, pool_c = [], [], [], []
rows = []
for tag in CELLS:
    d = os.path.join(POOL, tag)
    a, b, wa, wb, la, lb, MA, MB = [], [], [], [], [], [], [], []
    for k in range(1, 61):
        f1 = os.path.join(d, "m%02d.md" % k)
        f2 = os.path.join(d, "m%02d_r2.md" % k)
        f3 = os.path.join(d, "m%02d_r2c.md" % k)
        if not in_scope(f1):
            continue
        if not (os.path.exists(f2) and os.path.getsize(f2) > 200):
            continue
        if not (os.path.exists(f3) and os.path.getsize(f3) > 200):
            continue
        ma, mb = delivery(rd(f2)), delivery(rd(f3))
        MA.append(ma)
        MB.append(mb)
        a.append(ma["cliche"])
        b.append(mb["cliche"])
        wa.append(ma["win"])
        wb.append(mb["win"])
        la.append(ma["cjk"] < 764)
        lb.append(mb["cjk"] < 764)
    if not a:
        print("%-12s 无可配对篇" % tag)
        continue
    dd = [y - x for x, y in zip(a, b)]
    n = len(dd)
    sd = st.stdev(dd) if n > 1 else 0.0
    mde = 2.8 * sd / math.sqrt(n) if n else 0.0
    dw = 100.0 * (sum(wb) - sum(wa)) / n
    dl = st.mean([yb["cjk"] - xb["cjk"] for xb, yb in zip(MA, MB)])
    print("%-12s %4d %9.3f %9.3f %+9.3f %9.3f | %+8.1f %+8.1f | %7d %7d" %
          (tag, n, st.mean(a), st.mean(b), st.mean(dd), mde, dw, dl, sum(la), sum(lb)))
    pool_d += dd
    pool_w += list(zip(wa, wb))
    pool_l += list(zip(la, lb))
    pool_c += [(x["cjk"], y["cjk"]) for x, y in zip(MA, MB)]
    rows.append(dict(tag=tag, n=n, r2=round(st.mean(a), 4), r2c=round(st.mean(b), 4),
                     d=round(st.mean(dd), 4), mde=round(mde, 4), dwin=round(dw, 2), dcjk=round(dl, 2)))

n = len(pool_d)
sd = st.stdev(pool_d)
mde = 2.8 * sd / math.sqrt(n)
dw = 100.0 * (sum(y for _, y in pool_w) - sum(x for x, _ in pool_w)) / n
dl_short = 100.0 * (sum(y for _, y in pool_l) - sum(x for x, _ in pool_l)) / n
dcjk = st.mean(y - x for x, y in pool_c)
print("-" * 108)
print("全池配对 n=%d：Δ套话 %+.3f（配对 MDE %.3f）｜ Δ∧ %+.1fpp ｜ Δ汉字 %+.1f ｜ 短于764 比例变化 %+.1fpp"
      % (n, st.mean(pool_d), mde, dw, dcjk, dl_short))
print("（Δ 为负 = 禁词扩写把该指标压低）⇒ 断言：%s" %
      ("套话显著下降（|Δ| > MDE）" if abs(st.mean(pool_d)) > mde else "未能证明套话下降"))

print("\n" + "=" * 108)
print("二、SD 是否随均值等比放大（若成立 ⇒ 相对 MDE 与 n 无关，压均值比加样本有效）")
print("=" * 108)
pts = []
for tag in CELLS:
    d = os.path.join(POOL, tag)
    for ver in ("m%02d_r2.md", "m%02d_r2c.md"):
        vals = [delivery(rd(os.path.join(d, ver % k)))["cliche"] for k in range(1, 61)
                if os.path.exists(os.path.join(d, ver % k)) and os.path.getsize(os.path.join(d, ver % k)) > 200]
        if len(vals) > 5:
            pts.append((tag, "r2" if "r2.md" in ver else "r2c", st.mean(vals), st.stdev(vals)))
            print("  %-12s %-4s μ=%7.3f  SD=%7.3f  SD/μ=%5.2f  MDE_density=%6.3f" %
                  (pts[-1][0], pts[-1][1], pts[-1][2], pts[-1][3], pts[-1][3] / pts[-1][2],
                   2.8 * pts[-1][3] * math.sqrt(2.0 / len(vals))))
xs = [p[2] for p in pts]
ys = [p[3] for p in pts]
r = ((len(xs) * sum(x * y for x, y in zip(xs, ys)) - sum(xs) * sum(ys)) /
     math.sqrt(max((len(xs) * sum(x * x for x in xs) - sum(xs) ** 2) *
                   (len(xs) * sum(y * y for y in ys) - sum(ys) ** 2), 1e-9)))
slope = sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs)
print("\n⇒ μ 与 SD 的相关 r = %.3f（n=%d 个 格×工序 组合）；过原点回归 SD ≈ %.2f·μ" % (r, len(pts), slope))
print("⇒ 若 r 高且斜率 ≈1：**相对 MDE ≈ 2.8·(SD/μ)·√(2/n) 与绝对水平无关** ⇒ "
      "在套话高的格上，把 n 翻倍只把 MDE 降到 0.707 倍，而把 μ 压到 0.4 倍能直接把可断言差距放大 2.5 倍。")
json.dump({"paired_cells": rows, "pooled": {"n": n, "d": round(st.mean(pool_d), 4),
                                            "mde": round(mde, 4), "dwin_pp": round(dw, 2),
                                            "dshort_pp": round(dl_short, 2)},
           "mean_sd": [{"tag": t, "ver": v, "mu": round(m, 4), "sd": round(s, 4)} for t, v, m, s in pts],
           "r_mu_sd": round(r, 4), "slope": round(slope, 4)},
          open(os.path.join(ROOT, "results", "qa_widen_pool946b.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_widen_pool946b.json")
