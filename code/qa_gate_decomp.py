# -*- coding: utf-8 -*-
"""`plans/437`：三档门的失败归因分解（互斥 + 非互斥两套口径）。零额外调用。

用法：python -X utf8 code/qa_gate_decomp.py
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26
ARMS = [(1, "a_p12_v2"), (2, "a_p17_s2_base"), (3, "a_p18_s3_base"), (4, "a_p13_s4_base")]
NAMES = ["偏短", "偏长", "C3非零", "O3c低", "O3c高", "通过"]


def load(tag, scene):
    return [BS.feat(f.read_text(encoding="utf-8-sig"))
            for f in sorted((POOL / tag).glob("s%dc*.md" % scene))]


def rank(d):
    if d["len"] < 600:
        return 0
    if d["len"] > 900:
        return 1
    if d["C3"] > 0:
        return 2
    if d["O3c"] < LO:
        return 3
    if d["O3c"] > HI:
        return 4
    return 5


def main() -> int:
    print("—— 互斥口径（先长度、再 C3、再 O3c）——")
    print("%-4s %4s %7s %6s %6s %7s %6s %6s %6s" %
          ("场景", "n", "中位", *NAMES))
    tot = [0] * 6
    per_scene = {}
    for scene, tag in ARMS:
        ds = load(tag, scene)
        if not ds:
            print("s%d 缺格" % scene)
            continue
        c = [0] * 6
        for d in ds:
            c[rank(d)] += 1
        per_scene[scene] = (ds, c)
        for i in range(6):
            tot[i] += c[i]
        print("%-4s %4d %7.1f %6d %6d %7d %6d %6d %6d  (通过 %.1f%%)" %
              ("s%d" % scene, len(ds), st.median([d["len"] for d in ds]),
               *c, 100 * c[5] / len(ds)))

    n_all = sum(tot)
    fails = n_all - tot[5]
    print("\n合并 n=%d，失败 %d（%.1f%%）" % (n_all, fails, 100 * fails / n_all))
    print("失败份额：" + "，".join("%s %.1f%%" % (NAMES[i], 100 * tot[i] / fails)
                                 for i in range(5) if tot[i]))

    print("\n—— 非互斥口径（各类独立计数，可重叠）——")
    print("%-4s %6s %6s %6s %6s %6s" % ("场景", "短<600", "长>900", "C3>0", "O3c<带", "O3c>带"))
    for scene, tag in ARMS:
        ds = load(tag, scene)
        if not ds:
            continue
        print("%-4s %6d %6d %6d %6d %6d" %
              ("s%d" % scene,
               sum(1 for d in ds if d["len"] < 600),
               sum(1 for d in ds if d["len"] > 900),
               sum(1 for d in ds if d["C3"] > 0),
               sum(1 for d in ds if d["O3c"] < LO),
               sum(1 for d in ds if d["O3c"] > HI)))

    # 判据
    short_share = {s: v[1][0] / len(v[0]) for s, v in per_scene.items()}
    print("\nJ1 s4 偏短比例最高：%s ⇒ %s"
          % ("，".join("s%d %.1f%%" % (s, 100 * x) for s, x in sorted(short_share.items())),
             "成立" if max(short_share, key=short_share.get) == 4 else "**未成立**"))
    shares = [100 * tot[i] / fails for i in range(5)]
    print("J2 合并失败里偏短份额最大：%.1f%% vs 其余最大 %.1f%% ⇒ %s"
          % (shares[0], max(shares[1:]), "成立" if shares[0] == max(shares) else "**未成立**"))
    o3 = max(shares[3], shares[4])
    print("J3 O3c 出带是最小失败源（<10%%）：%.1f%% ⇒ %s" % (o3, "成立" if o3 < 10 else "**未成立**"))

    ds4, c4 = per_scene[4]
    relaxed = sum(1 for d in ds4 if 550 <= d["len"] <= 900 and d["C3"] == 0 and LO <= d["O3c"] <= HI)
    base = c4[5]
    print("J4 门改 550–900 后 s4 严格率 %.1f%% → %.1f%%（+%.1fpp）⇒ %s"
          % (100 * base / len(ds4), 100 * relaxed / len(ds4),
             100 * (relaxed - base) / len(ds4), "成立" if 100 * (relaxed - base) / len(ds4) >= 15 else "**未成立**"))
    print("\n注：互斥优先级是人为规定的；非互斥口径见上表。J4 只是敏感性示意，不是提议改门。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
