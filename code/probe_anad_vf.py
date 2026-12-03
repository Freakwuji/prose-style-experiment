# -*- coding: utf-8 -*-
"""v3.15-f：把「词被句读切成两半」（夜班‖夜班时）接回严格口径。

## 为什么（来自 h6 人类标注）
p4 甲那一段人写：「夜班、坐，坐，浮子，浮子，拧阀门，拧……现象极其严重」。
- 严格口径只认 1 条（坐‖坐一整夜）；
- 「夜班‖夜班时」「浮子‖浮子往」**不认**——因为下句第 1 字不是末字，是同一个词的第二个字；
- 宽口径全认，但也会认「江‖汉江」「的‖有的」这种假阳性。

⇒ 需要的是：**下句首位重合（严格）∪ 两字及以上的词级重合（同一个词被切开）**。

## 定义（v3.15-f）
相邻分句 a、b，命中共有**最长公共「a 的后缀 = b 的前缀」**：
- 长度 ≥ 2 → 计 1（词级，如「夜班/夜班时」「浮子/浮子往」「拧阀门/拧完」不算，因为「拧」只有 1 字）；
- 长度 = 1 且 b 以该字开头 → 计 1（严格，如「坐/坐一整夜」）；
- 长度 = 1 但该字在 b 的第 2 位 → **不计**（「江/汉江」「的/有的」「们/他们」）。

## 用法：python -X utf8 code/probe_anad_vf.py [--json results/anad_vf.json]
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

import gate_axes as G            # noqa: E402
import repetition_probe as R     # noqa: E402
from probe_defects import rate_of_text     # noqa: E402
from probe_anad_strict import rate_strict, window_texts   # noqa: E402

CJK = G.CJK


def hits_vf(text: str) -> int:
    h = 0
    for s in R.sentences(text):
        cs = R.clauses(s)
        for a, b in zip(cs, cs[1:]):
            if not a or not b:
                continue
            if not ("\u4e00" <= a[-1] <= "\u9fff"):
                continue
            # 最长公共：a 的后缀 == b 的前缀
            best = 0
            for L in range(1, min(len(a), len(b)) + 1):
                if a[-L:] == b[:L]:
                    best = L
            if best >= 2:
                h += 1
            elif best == 1 and b[0] == a[-1]:
                h += 1
    return h


def rate_vf(text: str) -> float:
    return hits_vf(text) * 1000.0 / max(len(CJK.findall(text)), 1)


def pct(vals, q):
    v = sorted(vals)
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="results/anad_vf.json")
    ap.add_argument("--pools", action="store_true", help="额外跑四位作家池的分布")
    a = ap.parse_args()

    # ① 人类池：三口径分布
    LIU = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    wins = window_texts(LIU.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n"), 200)
    hw = [rate_vf(w) for w in wins]
    hs = [rate_strict(w) for w in wins]
    hwd = [rate_of_text(w) for w in wins]
    print("人类池（刘慈欣 200 窗口）三口径：")
    print("%-10s %8s %8s %8s" % ("口径", "P50", "P90", "P95"))
    for nm, v in (("严格 v-e", hs), ("词级 v-f", hw), ("宽 v-d", hwd)):
        print("%-10s %8.2f %8.2f %8.2f" % (nm, pct(v, .5), pct(v, .9), pct(v, .95)))

    # ② 关键样本
    cases = [("h6人评点名段", "results/eval_texts_h6/r101_s2.md", None),
             ("R101-s1", "results/samples_r97/s1n12.md", None),
             ("R102-s1", "results/samples_r102/s1n13.md", None),
             ("R103-s1b", "results/samples_r103/s1n14b.md", None),
             ("真人-s3", "evals/blind/r6/src/s3.txt", None),
             ("真人-s4", "evals/blind/r6/src/s4.txt", None)]
    print("\n关键样本：")
    print("%-14s %8s %8s %8s" % ("样本", "严格", "词级", "宽"))
    rows = []
    for nm, rel, _ in cases:
        f = ROOT / rel
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8", errors="replace")
        r = {"name": nm, "strict": round(rate_strict(t), 2),
             "vf": round(rate_vf(t), 2), "wide": round(rate_of_text(t), 2)}
        rows.append(r)
        print("%-14s %8.2f %8.2f %8.2f" % (nm, r["strict"], r["vf"], r["wide"]))

    # ③ 点名段单独看（±60 字窗口）
    f = ROOT / "results/eval_texts_h6/r101_s2.md"
    if f.exists():
        full = f.read_text(encoding="utf-8", errors="replace")
        win = full[636:833]
        print("\n人评点名窗口（636–833）：严格 %.2f · 词级 %.2f · 宽 %.2f（/千汉字）" % (
            rate_strict(win), rate_vf(win), rate_of_text(win)))
        print("  → 词级口径 %s该段" % ("认出" if rate_vf(win) > rate_vf(full) else "未认出"))

    # ④ 1c 拆半：阈值候选
    rnd = random.Random(7)
    v = hw[:]
    rnd.shuffle(v)
    A, B = v[:len(v) // 2], v[len(v) // 2:]
    print("\n1c 拆半（词级口径，半 A 定阈 → 半 B 误杀）：")
    for thr in (2.0, 3.0, 4.0):
        print("  阈值 %.1f → 误杀 %.1f%%" % (thr, 100 * sum(1 for x in B if x > thr) / len(B)))
    print("  半 A 的 P95 = %.2f" % pct(A, .95))

    out = {"human_pool": {"n": len(hw), "vf": {"p50": pct(hw, .5), "p90": pct(hw, .9), "p95": pct(hw, .95)},
                          "strict": {"p95": pct(hs, .95)}, "wide": {"p95": pct(hwd, .95)}},
           "cases": rows}

    # ⑤ 四池分布 + >3.0 计数（登记前必做）
    if a.pools:
        import h_band as HB
        import probe_anad_axis as AX
        print("\n各作家池（词级口径，各 120 窗口）：")
        print("%-8s %6s %8s %8s %8s %6s" % ("池", "窗口", "P50", "P90", "P95", ">3.0"))
        pools = {}
        for nm, d, loader in (("刘慈欣", None, None), ("何夕", AX.HEXI, HB.load_files),
                              ("王晋康", AX.WANG, None), ("韩松", AX.HAN, None)):
            if d is None:
                vals = hw[:120]
            else:
                works = loader(d) if loader else HB.load_sections(d)
                works, _ = HB.dedupe(works)
                txt = "\n".join(t for _, t in works)
                vals = [rate_vf(w) for w in window_texts(txt, 120)]
            if not vals:
                continue
            pools[nm] = {"n": len(vals), "p50": round(pct(vals, .5), 2), "p90": round(pct(vals, .9), 2),
                         "p95": round(pct(vals, .95), 2), "over3": sum(1 for x in vals if x > 3.0)}
            print("%-8s %6d %8.2f %8.2f %8.2f %6d" % (
                nm, len(vals), pct(vals, .5), pct(vals, .9), pct(vals, .95), pools[nm]["over3"]))
        tot = sum(p["n"] for p in pools.values())
        over = sum(p["over3"] for p in pools.values())
        print("  合计 %d 窗口，>3.0 共 %d 个（%.1f%%）" % (tot, over, 100.0 * over / max(tot, 1)))
        out["pools"] = pools
    (ROOT / a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
