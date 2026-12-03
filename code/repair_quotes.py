# -*- coding: utf-8 -*-
"""引号配对修复（纯机械、不调模型），v2。

背景（plans/139）：`repair_bc2.py` 曾经把模型输出首尾的引号一律剥掉，
原文里配对好的引号因此少了一个端点。该行已修，但**已产出的稿子仍带坏引号**。

v2 规则（保证收敛到配对）：
  1. 深度为 0 时遇到 ” → 判为多余，删掉（这是修复留下的 `！”…！”` 形态）。
  2. 段末（\n\n）或文末仍有未闭合的 “ → 就在断点处补 ”。
不插入句中、不产生 `？””` 这类双引号。
"""
import argparse
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def fix(text: str) -> tuple[str, int]:
    if text.count("“") == text.count("”"):
        return text, 0
    out, depth, changed = [], 0, 0
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "“":
            depth += 1
            out.append(ch)
        elif ch == "”":
            if depth == 0:
                changed += 1          # 多余的开引号，丢掉
            else:
                depth -= 1
                out.append(ch)
        elif ch == "\n" and text.startswith("\n\n", i) and depth > 0:
            out.append("”" * depth)   # 段末断开时把没闭合的引号收掉
            changed += depth
            depth = 0
            out.append("\n\n")
            i += 2
            continue
        else:
            out.append(ch)
        i += 1
    if depth > 0:
        out.append("”" * depth)
        changed += depth
    return "".join(out), changed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src_dir", required=True)
    ap.add_argument("--out_dir", required=True)
    a = ap.parse_args()
    sd, od = Path(a.src_dir), Path(a.out_dir)
    od.mkdir(parents=True, exist_ok=True)
    fixed = tot = moves = left = 0
    for p in sorted(sd.glob("*.md")):
        t = p.read_text(encoding="utf-8-sig")
        t2, k = fix(t)
        tot += 1
        if k:
            fixed += 1
            moves += k
        if t2.count("“") != t2.count("”"):
            left += 1
        (od / p.name).write_text(t2, encoding="utf-8")
    print("引号修复：%d / %d 份被改，共补删 %d 个引号；修后仍不配对 %d 份 → %s"
          % (fixed, tot, moves, left, od))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
