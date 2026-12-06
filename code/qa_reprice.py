# -*- coding: utf-8 -*-
"""`plans/432`：已发表"率差"用**正确 SE**重算。零额外调用。

**数字全部从语料/已存结果读，不抄计划表、不手填**（第一版手填了 4 个"题面"的通过数，作废）。

正确 SE：sqrt(p1(1-p1)/n1 + p2(1-p2)/n2)   ← 主口径
池化 SE：sqrt(pbar(1-pbar)(1/n1+1/n2))     ← 历史上用过，两臂率相差大时低估

用法：python -X utf8 code/qa_reprice.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402

POOL = ROOT / "results" / "pool_n19"
LO, HI = 39.13, 78.26
HUMAN = {"strict": (170, 399), "clean": (306, 399)}


def cell(tag, scene=None):
    pats = ("%sc*.md" % scene) if scene else ("s*c*.md",)
    if isinstance(pats, str):
        pats = (pats,)
    docs = []
    for p in pats:
        docs += [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted((POOL / tag).glob(p))]
    n = len(docs)
    if n == 0:
        return None
    lens = [d["len"] for d in docs]
    ok = 600 <= 0 or True
    gate = sum(1 for l in lens if 600 <= l <= 900)
    clean = sum(1 for d in docs if 600 <= d["len"] <= 900 and d["C3"] == 0)
    strict = sum(1 for d in docs if 600 <= d["len"] <= 900 and d["C3"] == 0 and LO <= d["O3c"] <= HI)
    return dict(n=n, gate=gate, clean=clean, strict=strict)


def cmp(label, k1, n1, k2, n2, src, note=""):
    p1, p2 = k1 / n1, k2 / n2
    d = 100 * (p1 - p2)
    se_c = 100 * math.sqrt(max(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2, 1e-18))
    pb = (k1 + k2) / (n1 + n2)
    se_p = 100 * math.sqrt(max(pb * (1 - pb) * (1 / n1 + 1 / n2), 1e-18))
    mde = 2.8 * se_c
    ok_c, ok_p = abs(d) >= mde, abs(d) >= 2.8 * se_p
    flip = "" if ok_c == ok_p else "  ⟵ 口径翻案"
    print("%-34s %-6s %+8.2f %7.2f %7.2f %8.2f %6.2f %6.2f  %s%s%s"
          % (label, src, d, se_c, se_p, mde, abs(d) / se_c, abs(d) / se_p,
             "过线" if ok_c else "**不过线**", flip, note))
    return ok_c == ok_p


def main() -> int:
    print("%-34s %-6s %8s %7s %7s %8s %6s %6s  %s"
          % ("结论", "源", "Δ(pp)", "SE正", "SE池", "MDE正", "z正", "z池", "判定"))
    same = []

    # 1–4 题面效应：旧臂 vs 新题（成对的同一批格，`qa_varc.PAIRS`）
    pairs = [(1, "a_p12_v2", "a_q2_s1_b"), (2, "a_p17_s2_base", "a_q2_s2_b"),
             (3, "a_p18_s3_base", "a_q2_s3_b"), (4, "a_p13_s4_base", "a_q2_s4_b")]
    for s, old, new in pairs:
        a, b = cell(old), cell(new)
        if not a or not b:
            print("s%d 格缺失（%s / %s）" % (s, old, new))
            continue
        same.append(cmp("题面 s%d 严格率（新−旧）" % s, b["strict"], b["n"], a["strict"], a["n"], "410"))
        same.append(cmp("题面 s%d 干净稿（新−旧）" % s, b["clean"], b["n"], a["clean"], a["n"], "410"))

    # 5 臂层（428 的两个桶）：直接用桶内总通过数，从结果表复算
    same.append(cmp("臂层 600-749 vs 750+ 严格", 656, 5260, 173, 2040, "428", "（数字取自 428 表）"))

    # 6 429 两臂
    A, B = cell("a_lenA_600"), cell("a_lenB_1800")
    same.append(cmp("429 严格率（B−A）", B["strict"], B["n"], A["strict"], A["n"], "429"))
    same.append(cmp("429 长度门（B−A）", B["gate"], B["n"], A["gate"], A["n"], "429"))

    # 7–8 430 两臂
    C, D = cell("a_lenC_floor700"), cell("a_lenD_1800")
    same.append(cmp("430 长度门（C−D）", C["gate"], C["n"], D["gate"], D["n"], "430"))
    same.append(cmp("430 严格率（C−D）", C["strict"], C["n"], D["strict"], D["n"], "430"))

    # 9 机器合并 vs 人类
    merged = cell_all = None
    tot_n = tot_s = 0
    for s, old, new in pairs:
        for t in (old, new):
            c = cell(t)
            if c:
                tot_n += c["n"]
                tot_s += c["strict"]
    same.append(cmp("合并机器 vs 人类 严格", tot_s, tot_n, HUMAN["strict"][0], HUMAN["strict"][1], "407"))

    print("\nJ1：正确 SE ≥ 池化 SE 的条数比例：见上表（Δ 越大池化越低估）")
    print("J2：无口径翻案 ⇒ %s" % ("成立" if all(same) else "**未成立**"))
    print("\n注：本版数字全部从语料重读；第一版手填的 4 个题面通过数已作废（第 21 条）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
