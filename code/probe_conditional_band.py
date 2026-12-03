# -*- coding: utf-8 -*-
"""条件带：拿「对话占比相近」的真人窗口当参照，能不能修掉 H 带的对话偏见？

## 问题（来自 plans/68）
H 带用整部作品的 1000 字均匀窗口建，人评用 670 字节选。节选到对话多的段落就集体出带
（`quote_pct / quote_len / para_end_*`），200 个真人节选里只有 10.5% 能到 13/13。
**这不一定是节选「不像人」，而是参照分布不匹配。**

## 做法
不用改轴，只改**参照集**：
1. 把 H 池（何夕/王晋康/韩松）的 1000 字窗口全算一遍，记录每窗口的 `quote_pct`；
2. 对任一待判文本 t，只用 `|win.quote_pct − t.quote_pct| ≤ ±8pp` 的窗口当参照（不足 30 个则放宽到 ±15pp）；
3. 在这个子集上重算 P10/P90，得到「同对话占比条件下」的每轴上下界与在带根数。

若条件带能把真人节选从 10/13 拉回 12–13，而机器文本仍停在 12–13，
说明**轴本身没坏，坏的是拿全库均值去比一段对话**。

用法：python -X utf8 code/probe_conditional_band.py [--n 200]
输出：results/conditional_band.json
"""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G          # noqa: E402
import h_band as HB            # noqa: E402
import probe_anad_axis as AX   # noqa: E402
from probe_h_excerpt import corpora, excerpt   # noqa: E402

CJK = G.CJK
SPEC = ROOT / "results" / "eval_specs" / "h7.json"


def pct(vals, q):
    v = sorted(vals)
    if not v:
        return float("nan")
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def h_windows(n_each: int = 120):
    """H 池的 1000 字窗口原文（与 gate_calibration 同一套装载器）。"""
    out = []
    for d, loader in ((AX.HEXI, HB.load_files), (AX.WANG, None), (AX.HAN, None)):
        if not d.exists():
            continue
        works = loader(d) if loader else HB.load_sections(d)
        works, _ = HB.dedupe(works)
        text = "\n".join(t for _, t in works)
        step = max(G.WIN, (len(text) - G.WIN) // max(n_each * 2, 1))
        i = 0
        got = 0
        while got < n_each and i < len(text) - G.WIN:
            chunk = text[i:i + G.WIN]
            i += step
            if len(CJK.findall(chunk)) < 600 or chunk.count("\n") < 3:
                continue
            out.append(chunk)
            got += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    a = ap.parse_args()

    print("建参照集……")
    wins = h_windows()
    w_ax = []
    for w in wins:
        ax = G.axes(w)
        if ax:
            w_ax.append(ax)
    print("  参照窗口 %d 个（用了 %d）" % (len(wins), len(w_ax)))
    qs = [ax["quote_pct"] for ax in w_ax]
    print("  对话占比分布：P10 %.1f / P50 %.1f / P90 %.1f" % (pct(qs, .1), pct(qs, .5), pct(qs, .9)))

    def free_band(text_ax):
        stt = {k: {"p10": pct([ax[k] for ax in w_ax], .10), "p90": pct([ax[k] for ax in w_ax], .90)}
               for k in G.ALL_AXES}
        return stt

    global_stats = {k: {"p10": pct([ax[k] for ax in w_ax], .10),
                        "p90": pct([ax[k] for ax in w_ax], .90)} for k in G.ALL_AXES}

    def cond_band(q, tol=8.0):
        sub = [ax for ax in w_ax if abs(ax["quote_pct"] - q) <= tol]
        if len(sub) < 30:
            sub = [ax for ax in w_ax if abs(ax["quote_pct"] - q) <= 15.0]
        if len(sub) < 15:
            sub = w_ax
        return ({k: {"p10": pct([ax[k] for ax in sub], .10), "p90": pct([ax[k] for ax in sub], .90)}
                 for k in G.ALL_AXES}, len(sub))

    def inband(ax, stats):
        return sum(1 for k in G.ALL_AXES if stats[k]["p10"] <= ax[k] <= stats[k]["p90"])

    # ① 真人节选
    rnd = random.Random(23)
    rows = []
    corps = corpora()
    for name, text in corps:
        got = 0
        while got < a.n // max(len(corps), 1):
            e = excerpt(text, 670, rnd)
            if not e:
                break
            ax = G.axes(e)
            if not ax:
                continue
            stt, ns = cond_band(ax["quote_pct"])
            rows.append({"author": name, "quote": round(ax["quote_pct"], 1),
                         "free": inband(ax, global_stats), "cond": inband(ax, stt), "n_ref": ns})
            got += 1

    print("\n真人节选（%d 个）：" % len(rows))
    print("  全库参照：中位 %.1f / 均值 %.2f" % (
        st.median([r["free"] for r in rows]), st.mean([r["free"] for r in rows])))
    print("  **条件参照**：中位 %.1f / 均值 %.2f" % (
        st.median([r["cond"] for r in rows]), st.mean([r["cond"] for r in rows])))
    print("  满 13/13：全库 %d → 条件 %d" % (
        sum(1 for r in rows if r["free"] == 13), sum(1 for r in rows if r["cond"] == 13)))
    print("  参照窗口数：中位 %d" % st.median([r["n_ref"] for r in rows]))

    # ② 机器文本（h7 的八段 + R102/R103 六份）
    mach = []
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    for p in spec["pairs"]:
        for s in ("a", "b"):
            ax = G.axes(p[s]["text"])
            if not ax:
                continue
            stt, ns = cond_band(ax["quote_pct"])
            mach.append({"id": "%s%s" % (p["id"], s), "quote": round(ax["quote_pct"], 1),
                         "free": inband(ax, global_stats), "cond": inband(ax, stt)})
    for rel in ("results/samples_r102/s1n13.md", "results/samples_r102/s2n13.md",
                "results/samples_r103/s1n14b.md", "results/samples_r103/s2n14.md"):
        f = ROOT / rel
        if not f.exists():
            continue
        ax = G.axes(f.read_text(encoding="utf-8", errors="replace"))
        if not ax:
            continue
        stt, ns = cond_band(ax["quote_pct"])
        mach.append({"id": Path(rel).stem, "quote": round(ax["quote_pct"], 1),
                     "free": inband(ax, global_stats), "cond": inband(ax, stt)})

    print("\n机器文本（%d 份）：" % len(mach))
    print("%-12s %7s %8s %8s" % ("文本", "对话%", "全库", "条件"))
    for m in mach:
        print("%-12s %7.1f %5d/13 %5d/13" % (m["id"], m["quote"], m["free"], m["cond"]))

    hmed_free = st.median([r["free"] for r in rows])
    hmed_cond = st.median([r["cond"] for r in rows])
    print("\n口径是否被修好：真人中位 %0.1f → %0.1f（目标：接近 13 的一半以上劣势消失）" % (
        hmed_free, hmed_cond))
    print("机器中位：全库 %.1f / 条件 %.1f" % (
        st.median([m["free"] for m in mach]), st.median([m["cond"] for m in mach])))

    out = {"n_ref_windows": len(w_ax), "human": rows, "machine": mach,
           "human_median": {"free": hmed_free, "cond": hmed_cond}}
    (ROOT / "results" / "conditional_band.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ results/conditional_band.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
