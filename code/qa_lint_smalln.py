# -*- coding: utf-8 -*-
"""`plans/425`：扫"把 40 篇单格读数当结论引用"的句子。零额外调用。

规则（写死）：一行 / 一个逻辑段里 **同时** 出现
  ① 一个百分比（`\\d+\\.?\\d*%`），
  ② 一个"小样本"标记（`n=40` / `40 篇` / `n = 40` / `a_q2_s`），
  ③ **没有**"合并 / 池化 / n≈50 / 不可引用 / 单格"这类限定词
⇒ WARN「单格读数引用」。

用法：
  python -X utf8 code/qa_lint_smalln.py --selftest
  python -X utf8 code/qa_lint_smalln.py plans/407-B线交付报告v4-2026-12-07.md
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PCT = re.compile(r"\d+\.?\d*%")
SMALL = re.compile(r"n\s*=\s*40\b|40\s*篇|a_q2_s\d")
QUAL = re.compile(r"合并|池化|n≈50|不可引用|单格|7/8|越界|脆")

SELFTEST = """
正例1：s3新 严格率 25.00%（n=40），远低于人类。
正例2：a_q2_s1_b 的干净稿达到 57.5%。
正例3：新题格 22.5% 说明模型可以接近人类（40 篇）。
负例1：s3合并 160 篇，严格率 21.25%，低于人类下沿（场景合并值）。
负例2：s3新（n=40）越界 −2.35pp，n≈50 即转正 ⇒ 单格读数不可引用。
负例3：这一批零调用，没有百分比也不太相关。
"""


def scan_text(text):
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if PCT.search(s) and SMALL.search(s) and not QUAL.search(s):
            hits.append((i, s))
    return hits


def selftest():
    hits = scan_text(SELFTEST)
    lines = [h[1] for h in hits]
    tp = sum(1 for t in lines if t.startswith(("正例1", "正例2", "正例3")))
    fp = sum(1 for t in lines if t.startswith("负例"))
    ok = tp >= 3 and fp == 0
    print("自检：命中 %d 行 ⇒ TP=%d FP=%d ⇒ %s" % (len(hits), tp, fp, "PASS" if ok else "**FAIL**"))
    for i, s in hits:
        print("   L%-3d %s" % (i, s[:70]))
    return 0 if ok else 1


def main(argv):
    if "--selftest" in argv:
        return selftest()
    path = Path(argv[1]) if len(argv) > 1 else ROOT / "plans" / "407-B线交付报告v4-2026-12-07.md"
    text = path.read_text(encoding="utf-8")
    hits = scan_text(text)
    print("%s：命中 %d 行" % (path.name, len(hits)))
    for i, s in hits:
        print("  L%-4d %s" % (i, s[:110]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
