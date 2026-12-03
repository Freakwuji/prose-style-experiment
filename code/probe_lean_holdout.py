# -*- coding: utf-8 -*-
"""「5 根轴比 14 根轴分得更开」这个反直觉结果，做留出检验。

`plans/75` 的消融里选出的子集是用全部数据挑的（选择偏差），所以 0.755 可能是虚高。
本脚本把机器样本与真人节选各按奇偶分半，在 A/B 两半上分别算：
  ① 全 14 轴；② 节奏三根；③ 节奏+短句五根
若 5 根在**两半上都**高于 14 根，说明结论不是噪声。

用法：python -X utf8 code/probe_lean_holdout.py [--len 1000]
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
RHYTHM = ["sent_cv", "para_end_cv", "para_end_pron%"]
FIVE = RHYTHM + ["short4_pct", "three_short"]


def cnt(x: dict, ks: list[str]) -> int:
    n = 0
    for k in ks:
        if k == "anad":
            n += 1 if x.get("anad", 1e9) <= ANAD_THR else 0
        elif k in H and H[k]["p10"] <= x.get(k, -1e9) <= H[k]["p90"]:
            n += 1
    return n


def auc(pos, neg) -> float:
    win = 0.0
    for x in pos:
        for y in neg:
            win += 1.0 if x > y else (0.5 if x == y else 0.0)
    return win / (len(pos) * len(neg))


def sep(m, h, ks) -> float:
    v = auc([cnt(x, ks) for x in m], [cnt(x, ks) for x in h])
    return max(v, 1 - v)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--len", type=int, default=1000)
    a = ap.parse_args()
    L = a.len

    def feats(t):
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
    per = 200 // len(corps)
    for name, text in corps:
        got, tries = 0, 0
        while got < per and tries < 800:
            tries += 1
            e = excerpt(text, L, rnd)
            if not e:
                continue
            x = feats(e)
            if x:
                hum.append(x)
                got += 1
    print("机器 %d 份 / 真人 %d 份（%d 字段）" % (len(mach), len(hum), L))

    mA, mB = mach[0::2], mach[1::2]
    hA, hB = hum[0::2], hum[1::2]
    sets = [("全 14 轴", list(G.ALL_AXES) + ["anad"]), ("节奏三根", RHYTHM), ("节奏+短句五根", FIVE)]
    print("\n%-18s %8s %8s %8s" % ("轴集", "全量", "半 A", "半 B"))
    res = {}
    for nm, ks in sets:
        full = sep(mach, hum, ks)
        sa, sb = sep(mA, hA, ks), sep(mB, hB, ks)
        res[nm] = {"full": round(full, 3), "A": round(sa, 3), "B": round(sb, 3)}
        print("%-18s %8.3f %8.3f %8.3f" % (nm, full, sa, sb))

    five, allx = res["节奏+短句五根"], res["全 14 轴"]
    wins = [k for k in ("A", "B") if five[k] > allx[k]]
    print("\n五根轴在半 %s 上高于全 14 轴。" % ("、".join(wins) if wins else "（无）"))
    if len(wins) == 2:
        print("⇒ 结论稳定：在这批样本上，少轴确实分得更开（不是选择偏差造成的偶然）。")
    elif len(wins) == 1:
        print("⇒ 只在半 %s 成立，另一半不成立：**不稳定**，不能当作定论。" % wins[0])
    else:
        print("⇒ 两半都不成立：0.755 是选择偏差，撤回该结论。")

    (ROOT / "results" / "lean_holdout.json").write_text(
        json.dumps({"len": L, "sets": res, "n_machine": len(mach), "n_human": len(hum)},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/lean_holdout.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
