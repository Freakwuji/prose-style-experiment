# -*- coding: utf-8 -*-
"""严格口径漏掉了什么？——把同一段文本里的命中分成「严格也认」与「只有宽口径认」。

## 背景（plans/73 + h6_notes_axes）
h6 有位评者在 p4 甲 696–773 划了一整段：「夜班、坐，坐，浮子，浮子，拧阀门，拧……现象极其严重」。
但严格顶针（v3.15-e）在那一窗口只有 7.91，低于同文均值 10.49。为什么人类说「极其严重」而严格口径更低？

本脚本把窗口内每个分句边界的命中分类打印：
  - STRICT：下一分句**以**末字开头（如「他累了，累得…」）
  - WIDEONLY：末字只出现在下一分句**第 2 个字**（如「…三个夜班，夜班时…」——同一名词被句读切开）
并给出各自的计数与逐条原文，供人眼判断哪种才算人类说的「首尾接续」。

用法：python -X utf8 code/probe_anad_recall.py --file results/eval_texts_h6/p4a.txt --start 696 --end 773
      （不给参数时用 h6 的 p4 甲=R101 那份原文的同一段）
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import repetition_probe as R   # noqa: E402
import gate_axes as G          # noqa: E402

CJK = G.CJK


def classify(text: str):
    strict, wideonly = [], []
    for s in R.sentences(text):
        cs = R.clauses(s)
        for a, b in zip(cs, cs[1:]):
            if not a or not b:
                continue
            last = a[-1]
            if not ("\u4e00" <= last <= "\u9fff"):
                continue
            if b[0] == last:
                strict.append((a[-10:], b[:10]))
            elif last in R._head(b, 2):
                wideonly.append((a[-10:], b[:10]))
    return strict, wideonly


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default="results/eval_texts_h6/p4a.txt")
    ap.add_argument("--start", type=int, default=696)
    ap.add_argument("--end", type=int, default=773)
    ap.add_argument("--pad", type=int, default=60)
    a = ap.parse_args()

    f = ROOT / a.file
    if not f.exists():
        cands = sorted(ROOT.glob("results/eval_texts_h6/*.txt"))
        print("缺文件 %s；可用：" % a.file)
        for c in cands:
            print("  ", c.relative_to(ROOT))
        return 1
    full = f.read_text(encoding="utf-8", errors="replace")
    lo = max(0, a.start - a.pad)
    hi = min(len(full), a.end + a.pad)
    win = full[lo:hi]
    n = len(CJK.findall(win))

    print("文件 %s，窗口 %d–%d（%d 汉字）\n" % (a.file, lo, hi, n))
    print("原文：\n%s\n" % win.replace("\n", " ⏎ "))

    strict, wideonly = classify(win)
    print("严格认（下句以末字开头）：%d 条 → %.2f/千" % (len(strict), len(strict) * 1000 / max(n, 1)))
    for tail, head in strict:
        print("   「…%s‖%s…」" % (tail, head))
    print("\n只有宽口径认（末字在下句第 2 字，同一词被句读切开居多）：%d 条 → %.2f/千" % (
        len(wideonly), len(wideonly) * 1000 / max(n, 1)))
    for tail, head in wideonly:
        print("   「…%s‖%s…」" % (tail, head))

    print("\n结论提示：")
    print("  严格 %.2f/千 vs 宽 %.2f/千 —— 差额就是「同一名词被句读切成两半」的那类重复。"
          % (len(strict) * 1000 / max(n, 1), (len(strict) + len(wideonly)) * 1000 / max(n, 1)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
