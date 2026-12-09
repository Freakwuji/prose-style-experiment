# -*- coding: utf-8 -*-
"""`plans/933`：**版式还原的代价**（0 calls）。把管道压成一段的交付文本按原稿段数拆回，
量出 ΔO3c 带内率 / ΔC3=0 率 / Δ∧。不增删任何汉字，不覆写稿件。

用法：python -X utf8 code/qa_layout933.py
"""
from __future__ import annotations

import json
import os
import re
import sys
import argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD              # noqa: E402
from qa_banscrub import scrub         # noqa: E402
import band_twoside as BS             # noqa: E402

WIN = (764, 809)


def gates(t):
    """与 `code/qa_run912.py:gates` 同口径（本地复制，避免 import 触发其 argparse）。"""
    n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
    f = BS.feat(t)
    return dict(cjk=n, c3=f["C3"], o3c=f["O3c"],
                win=WIN[0] <= n <= WIN[1] and f["C3"] == 0 and 39.13 <= f["O3c"] <= 78.26)

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
CELLS = [("p1m1", "a_mat2_p1"), ("p1m2", "a_m2_p1m2"), ("p1m3", "a_m2_p1m3"),
         ("p2m1", "a_mat2_p2"), ("p2m2", "a_m2_p2m2"), ("p2m3", "a_m2_p2m3"),
         ("p3m1", "a_mat2_p3"), ("p3m2", "a_m2_p3m2"), ("p3m3", "a_m2_p3m3")]
SENT_END = "。！？…”"
WRITE = False


def paras(t):
    return [p for p in re.split(r"\n\s*\n|\n", t.strip()) if p.strip()]


def split_balanced(t, n):
    """按句末边界切成 n 段，各段字数尽量均衡；不增删汉字（只插换行）。"""
    sents, buf = [], ""
    for ch in t:
        buf += ch
        if ch in SENT_END and len(re.sub(r"[^\u4e00-\u9fff]", "", buf)) >= 25:
            sents.append(buf)
            buf = ""
    if buf.strip():
        sents.append(buf)
    if len(sents) < 2 or n <= 1:
        return [t]
    total = sum(len(re.sub(r"[^\u4e00-\u9fff]", "", s)) for s in sents)
    target, out, cur, curlen = total / float(n), [], [], 0
    for s in sents:
        L = len(re.sub(r"[^\u4e00-\u9fff]", "", s))
        if len(out) < n - 1 and curlen + L > target and cur:
            out.append("".join(cur))
            cur, curlen = [s], L
        else:
            cur.append(s)
            curlen += L
    if cur:
        out.append("".join(cur))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="把还原后的文本写到 tag_lay 目录（交付用）")
    a = ap.parse_args()
    global WRITE
    WRITE = a.write
    res, m1_bad, m2_bad = [], 0, 0
    aff_tot = n_tot = 0
    d_sub = dict(o3=0, c3=0, sw=0, n=0)
    d_cell = dict(o3=0, c3=0, sw=0, n=0)
    for cell, tag in CELLS:
        d = os.path.join(POOL, tag)
        o3a = c3a = swa = na = 0
        d_o3 = d_c3 = d_sw = 0
        aff = 0
        nb = 0
        for k in range(1, 61):
            f = os.path.join(d, "m%02d.md" % k)
            f2 = os.path.join(d, "m%02d_r2.md" % k)
            src = f2 if (os.path.exists(f2) and os.path.getsize(f2) > 100) else f
            if not os.path.exists(src):
                continue
            raw = open(src, encoding="utf-8-sig").read().strip()
            if not raw:
                continue
            v8 = scrub(AD.pipe(raw))[0]
            g0 = gates(v8)
            n_tot += 1
            o3a += (39.13 <= g0["o3c"] <= 78.26)
            c3a += (g0["c3"] == 0)
            swa += g0["win"]
            nb += 1
            if len(paras(v8)) != 1:
                continue
            aff += 1
            aff_tot += 1
            n_target = len(paras(open(f, encoding="utf-8-sig").read().strip()))
            rst = split_balanced(v8, max(2, n_target))
            t2 = "\n".join(rst)
            g1 = gates(t2)
            if WRITE and len(rst) >= 2:
                od = os.path.join(POOL, tag + "_lay")
                os.makedirs(od, exist_ok=True)
                open(os.path.join(od, "m%02d.md" % k), "w", encoding="utf-8").write(t2 + "\n")
            if g1["cjk"] != g0["cjk"]:
                m1_bad += 1
            if len(rst) >= 2 and len(paras(t2)) != len(rst):
                m2_bad += 1
            d_o3 += (39.13 <= g1["o3c"] <= 78.26) - (39.13 <= g0["o3c"] <= 78.26)
            d_c3 += (g1["c3"] == 0) - (g0["c3"] == 0)
            d_sw += g1["win"] - g0["win"]
            d_sub["n"] += 1
            d_cell["n"] += 1
            d_sub["o3"] += d_o3
            d_sub["c3"] += d_c3
            d_sub["sw"] += d_sw
            d_cell["o3"] += d_o3
            d_cell["c3"] += d_c3
            d_cell["sw"] += d_sw
        res.append(dict(cell=cell, tag=tag, n=nb, affected=aff,
                        o3_band_before=round(100.0 * o3a / nb, 1),
                        o3_band_after=round(100.0 * (o3a + d_o3) / nb, 1),
                        c3_before=round(100.0 * c3a / nb, 1),
                        c3_after=round(100.0 * (c3a + d_c3) / nb, 1),
                        sw_before=round(100.0 * swa / nb, 1),
                        sw_after=round(100.0 * (swa + d_sw) / nb, 1)))

    print("=" * 92)
    print("版式还原（把塌成一段的成品按原稿段数拆回，0 calls）")
    print("=" * 92)
    print("%-6s %4s %8s   %-15s %-15s %-15s" % ("格", "n", "塌段", "O3c带内 前→后", "C3=0 前→后", "∧ 前→后"))
    for r in res:
        print("%-6s %4d %8d   %5.1f → %5.1f   %5.1f → %5.1f   %5.1f → %5.1f" %
              (r["cell"], r["n"], r["affected"], r["o3_band_before"], r["o3_band_after"],
               r["c3_before"], r["c3_after"], r["sw_before"], r["sw_after"]))
    ncell = max(len(res), 1)
    n_sub = max(d_sub["n"], 1)
    print("\n受影响子集 n=%d（全池 %d 篇中 %d 篇，%.1f%%）：" %
          (d_sub["n"], n_tot, aff_tot, 100.0 * aff_tot / max(n_tot, 1)))
    print("  ΔO3c带内 %+0.1fpp  ΔC3=0 %+0.1fpp  Δ∧ %+0.1fpp（子集内逐篇差求和 / 子集 n）"
          % (100.0 * d_sub["o3"] / n_sub, 100.0 * d_sub["c3"] / n_sub, 100.0 * d_sub["sw"] / n_sub))
    dsw = 100.0 * d_sub["sw"] / max(n_tot, 1)
    print("全池口径 Δ∧ = %+0.2fpp（= 翻篇数 %d / %d 篇）⇒ M4 判定：**%s**" %
          (dsw, d_sub["sw"], n_tot,
           "可安全交付版式还原" if dsw >= -5.0 else "有代价，须给权衡（排版合格 vs ∧）"))
    print("M1（汉字数不变）%s ｜ M2（段数=原稿段数）异常 %d 篇" %
          ("通过" if m1_bad == 0 else "失败 %d 篇" % m1_bad, m2_bad))
    out = dict(cells=res, subset=dict(d_sub, total=n_tot, affected=aff_tot),
               dsw_mean_cell=round(dsw, 2), m1_fail=m1_bad, m2_bad=m2_bad,
               verdict="safe" if dsw >= -5.0 else "costly")
    p = os.path.join(ROOT, "results", "qa_layout933.json")
    open(p, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    print("→", p)


if __name__ == "__main__":
    main()
