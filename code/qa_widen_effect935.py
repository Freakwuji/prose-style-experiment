# -*- coding: utf-8 -*-
"""**widen 工序的配对效应**（0 calls）：同一篇 widen 前（`m_kk.md`）vs 后（`m_kk_r2.md`）。

`A574` 用的是"旧半 vs 新半"，混杂了生成漂移；本脚本改成**同篇前后配对**，
直接量 widen（扩写重写）对套话密度、长度、落窗的净效应，并报配对 MDE。

用法：python -X utf8 code/qa_widen_effect935.py
"""
from __future__ import annotations

import json
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD              # noqa: E402
import band_twoside as BS             # noqa: E402
import qa_v5_lexical as LEX           # noqa: E402
from qa_banscrub import scrub         # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
WIN = (764, 809)
TAGS = ["a_mat2_p1", "a_m2_p1m2", "a_m2_p1m3", "a_mat2_p2", "a_m2_p2m2",
        "a_m2_p2m3", "a_mat2_p3", "a_m2_p3m2", "a_m2_p3m3"]


def read(t):
    n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
    f = BS.feat(t)
    return dict(cliche=LEX.feats(t)["cliche"], cjk=n,
                win=WIN[0] <= n <= WIN[1] and f["C3"] == 0 and 39.13 <= f["O3c"] <= 78.26,
                c3=f["C3"], o3c=f["O3c"])


rows = []
for tag in TAGS:
    d = os.path.join(POOL, tag)
    if not os.path.isdir(d):
        continue
    for k in range(1, 61):
        f1 = os.path.join(d, "m%02d.md" % k)
        f2 = os.path.join(d, "m%02d_r2.md" % k)
        if not (os.path.exists(f1) and os.path.exists(f2) and os.path.getsize(f2) > 100):
            continue
        a = read(scrub(AD.pipe(open(f1, encoding="utf-8-sig").read().strip()))[0])
        b = read(scrub(AD.pipe(open(f2, encoding="utf-8-sig").read().strip()))[0])
        rows.append(dict(tag=tag, k=k, c_before=a["cliche"], c_after=b["cliche"],
                         n_before=a["cjk"], n_after=b["cjk"],
                         win_before=a["win"], win_after=b["win"]))

n = len(rows)
print("=" * 86)
print("widen 配对效应（同篇前后；n=%d 篇，覆盖 %d 格）" % (n, len({r["tag"] for r in rows})))
print("=" * 86)
if not n:
    print("（尚无成对稿件：需同一 k 同时存在 m_kk.md 与 m_kk_r2.md）")
    raise SystemExit

dc = [r["c_after"] - r["c_before"] for r in rows]
dn = [r["n_after"] - r["n_before"] for r in rows]
mb, ma = st.mean(r["c_before"] for r in rows), st.mean(r["c_after"] for r in rows)
sdd = st.stdev(dc) if n > 1 else 0.0
mde = 2.8 * sdd / (n ** 0.5)
down = sum(1 for x in dc if x < 0)
up = sum(1 for x in dc if x > 0)
wb = sum(r["win_before"] for r in rows)
wa = sum(r["win_after"] for r in rows)

print("套话密度  前 %.3f → 后 %.3f（差 %+.3f，即 %.2f 倍）" % (mb, ma, ma - mb, ma / max(mb, 1e-9)))
print("  配对差 mean=%+.3f  SD=%.3f  n=%d ⇒ **配对 MDE=%.3f** ⇒ |差| %s MDE" %
      (st.mean(dc), sdd, n, mde, "**超**" if abs(st.mean(dc)) > mde else "在"))
print("  逐篇方向：下降 %d 篇 / 上升 %d 篇 / 不变 %d 篇（符号检验参考）" % (down, up, n - down - up))
print("长度（汉字）前 %.1f → 后 %.1f（差 %+.1f）" %
      (st.mean(r["n_before"] for r in rows), st.mean(r["n_after"] for r in rows), st.mean(dn)))
print("落窗率      前 %.1f%% → 后 %.1f%%（差 %+.1fpp）" %
      (100.0 * wb / n, 100.0 * wa / n, 100.0 * (wa - wb) / n))

print("\n按格分解：")
print("%-14s %4s %9s %9s %8s %9s" % ("格", "n", "前套话", "后套话", "Δ", "Δ落窗pp"))
for tag in TAGS:
    sub = [r for r in rows if r["tag"] == tag]
    if not sub:
        continue
    m1 = st.mean(r["c_before"] for r in sub)
    m2 = st.mean(r["c_after"] for r in sub)
    w1 = 100.0 * sum(r["win_before"] for r in sub) / len(sub)
    w2 = 100.0 * sum(r["win_after"] for r in sub) / len(sub)
    print("%-14s %4d %9.3f %9.3f %+8.3f %+9.1f" % (tag, len(sub), m1, m2, m2 - m1, w2 - w1))

out = dict(n=n, cliche_before=round(mb, 4), cliche_after=round(ma, 4),
           mean_diff=round(st.mean(dc), 4), sd_diff=round(sdd, 4), mde_paired=round(mde, 4),
           n_down=down, n_up=up, cjk_before=round(st.mean(r["n_before"] for r in rows), 1),
           cjk_after=round(st.mean(r["n_after"] for r in rows), 1),
           win_before=round(100.0 * wb / n, 1), win_after=round(100.0 * wa / n, 1),
           per_tag={t: dict(n=len([r for r in rows if r["tag"] == t]),
                            before=round(st.mean(r["c_before"] for r in rows if r["tag"] == t), 3),
                            after=round(st.mean(r["c_after"] for r in rows if r["tag"] == t), 3))
                    for t in TAGS if any(r["tag"] == t for r in rows)},
           rows=rows)
p = os.path.join(ROOT, "results", "qa_widen_effect935.json")
open(p, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
print("→", p)
