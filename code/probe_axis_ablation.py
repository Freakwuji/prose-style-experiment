# -*- coding: utf-8 -*-
"""轴消融：14 根轴里每一根对「机器 vs 真人」分离度贡献多少。

思路：先把每份文本的 13 个轴值算一次缓存下来，之后每次「去掉一根轴」只是在缓存上重数在带根数，
所以 14 次消融几乎不额外花时间。

读数：去掉某轴后分离度（sep = max(AUC,1−AUC)）下降越多，该轴贡献越大；下降为负说明该轴在拖后腿。

用法：python -X utf8 code/probe_axis_ablation.py [--len 1000] [--json results/axis_ablation.json]
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G               # noqa: E402
from probe_h_excerpt import corpora, excerpt   # noqa: E402
from probe_anad_vf import rate_vf   # noqa: E402

CJK = G.CJK
GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
H = GATE["bands"]["H"]["stats"]
ANAD_THR = 3.5


def inband(ax: dict, drop: str | None) -> int:
    n = 0
    for k in G.ALL_AXES:
        if k == drop:
            continue
        if H[k]["p10"] <= ax.get(k, -1e9) <= H[k]["p90"]:
            n += 1
    if drop is None:
        n += 1 if ax.get("anad", 1e9) <= ANAD_THR else 0
    return n


def auc(pos, neg) -> float:
    win = 0.0
    for x in pos:
        for y in neg:
            win += 1.0 if x > y else (0.5 if x == y else 0.0)
    return win / (len(pos) * len(neg))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--len", type=int, default=1000)
    ap.add_argument("--json", default="results/axis_ablation.json")
    a = ap.parse_args()
    L = a.len

    def feats(t: str) -> dict | None:
        ax = G.axes(t)
        if not ax:
            return None
        ax = dict(ax)
        ax["anad"] = rate_vf(t)
        return ax

    mach = []
    for f in sorted(ROOT.glob("results/samples_*/*.md")):
        t = f.read_text(encoding="utf-8", errors="replace")
        if not (L * 0.8 <= len(CJK.findall(t)) <= L * 1.25):
            continue
        x = feats(t)
        if x:
            mach.append(x)
    corps = corpora()
    rnd = random.Random(31)
    hum = []
    per = 100 // len(corps)
    for name, text in corps:
        got, tries = 0, 0
        while got < per and tries < 400:
            tries += 1
            e = excerpt(text, L, rnd)
            if not e:
                continue
            x = feats(e)
            if x:
                hum.append(x)
                got += 1
    print("机器 %d 份 / 真人 %d 份（%d 字段）" % (len(mach), len(hum), L))

    def sep(drop=None) -> float:
        m = [inband(x, drop) for x in mach]
        h = [inband(x, drop) for x in hum]
        v = auc(m, h)
        return max(v, 1 - v)

    full = sep()
    print("\n全 14 轴分离度：%.3f\n" % full)
    print("%-18s %8s %8s" % ("去掉的轴", "分离度", "变化"))
    rows = []
    for k in list(G.ALL_AXES) + ["anad"]:
        s = sep(k)
        rows.append({"drop": k, "sep": round(s, 3), "delta": round(s - full, 3)})
        print("%-18s %8.3f %+8.3f" % (k, s, s - full))

    rows.sort(key=lambda r: r["delta"])
    print("\n贡献最大的三根（去掉后掉得最多）：")
    for r in rows[:3]:
        print("  %-16s %+.3f" % (r["drop"], r["delta"]))
    print("拖后腿的（去掉后反而升）：")
    bad = [r for r in rows if r["delta"] > 0.002]
    if bad:
        for r in bad:
            print("  %-16s %+.3f" % (r["drop"], r["delta"]))
    else:
        print("  无")

    # ② 子集：少几根轴能保住多少分离度
    def sep_sub(keys) -> float:
        def cnt(x, ks):
            n = 0
            for k in ks:
                if k == "anad":
                    n += 1 if x.get("anad", 1e9) <= ANAD_THR else 0
                elif k in H and H[k]["p10"] <= x.get(k, -1e9) <= H[k]["p90"]:
                    n += 1
            return n
        m = [cnt(x, keys) for x in mach]
        h = [cnt(x, keys) for x in hum]
        v = auc(m, h)
        return max(v, 1 - v)

    rhythm = ["sent_cv", "para_end_cv", "para_end_pron%"]
    subs = [("节奏三根", rhythm),
            ("节奏+短句五根", rhythm + ["short4_pct", "three_short"]),
            ("节奏+短句+逗号六根", rhythm + ["short4_pct", "three_short", "comma_per_sent"]),
            ("13 根（不含顶针）", list(G.ALL_AXES)),
            ("全 14 根", list(G.ALL_AXES) + ["anad"])]
    print("\n只用几根轴能保住多少分离度：")
    print("%-22s %6s %8s %8s" % ("轴集", "根数", "分离度", "相对全轴"))
    sub_rows = []
    for nm, ks in subs:
        s = sep_sub(ks)
        sub_rows.append({"set": nm, "n_axes": len(ks), "sep": round(s, 3), "rel": round(s - full, 3)})
        print("%-22s %6d %8.3f %+8.3f" % (nm, len(ks), s, s - full))

    (ROOT / a.json).write_text(json.dumps({"len": L, "full": round(full, 3), "rows": rows,
                                           "subsets": sub_rows,
                                           "n_machine": len(mach), "n_human": len(hum)},
                                          ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
