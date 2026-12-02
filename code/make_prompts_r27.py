# -*- coding: utf-8 -*-
"""R4-b：从 r26 逐字派生「新约束」prompt（严格单变量），并输出差异行号。

唯一改动 = 第 51–52 行「每一个自然段的最后一句都不超过八个字…」那一段。
其余逐字不变（含已知的两处内部矛盾，见 plans/23 §2）。

用法：
    python code/make_prompts_r27.py            # 写 results/prompts_r27/*.txt + diff 报告
"""
from __future__ import annotations

import difflib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "prompts_r26" / "s1n4.txt"
DST = ROOT / "results" / "prompts_r27"

OLD_BLOCK = """【段落怎么收】
每一个自然段的最后一句都不超过八个字，而且必须是一个动作或者一句对白，
不许用景物、不许用意象、不许用判断句收尾。"""

# 唯一改动：把「每一段」改成「约三分之一段」，并明确允许其余段落正常收尾。
NEW_BLOCK = """【段落怎么收】
大约三分之一的自然段这样收：最后一句不超过八个字，是一个动作或者一句对白；
其余段落按正常方式收尾，可以用景物、意象或者判断句。不要每一段都用短句收。"""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    src = SRC.read_text(encoding="utf-8-sig")
    if src.count(OLD_BLOCK) != 1:
        raise SystemExit(f"!! 源 prompt 里旧段末约束出现了 {src.count(OLD_BLOCK)} 次，不能安全替换")
    new = src.replace(OLD_BLOCK, NEW_BLOCK)
    DST.mkdir(parents=True, exist_ok=True)
    (DST / "old_s1n4.txt").write_text(src, encoding="utf-8")
    (DST / "new_s1n4.txt").write_text(new, encoding="utf-8")

    # 差异必须只有一处
    d = [l for l in difflib.unified_diff(src.splitlines(), new.splitlines(),
                                         "old", "new", lineterm="", n=0)
         if l[:1] in "+-" and l[:3] not in ("+++", "---")]
    print(f"源：{SRC.relative_to(ROOT)}（{len(src)} 字）")
    print(f"差异行数：{len(d)}（必须只有 OLD_BLOCK/NEW_BLOCK 的行）")
    for l in d:
        print("  " + l[:110])
    print(f"\n→ {DST.relative_to(ROOT)}/old_s1n4.txt  new_s1n4.txt")
    (DST / "diff.json").write_text(json.dumps({
        "src": str(SRC.relative_to(ROOT)),
        "only_change": "段末约束：每一段 → 约三分之一段",
        "old_block": OLD_BLOCK, "new_block": NEW_BLOCK,
        "diff_lines": d,
        "known_contradictions_kept": [
            "第25行「九到十一个自然段」vs 第31行「6 到 9 个自然段」",
            "第15行「四句短句 ≤9 字」vs 第35行「六字以下短句不超过 5 个」",
        ],
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
