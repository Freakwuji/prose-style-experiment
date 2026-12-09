# -*- coding: utf-8 -*-
"""投稿清单「数字来源」存在性核查：只查存在性 + 可运行性（不重算大数据）。

    python -X utf8 code/qq_cite_check.py          # 核全部
    python -X utf8 code/qq_cite_check.py --list   # 只列清单

规则：`docs/投稿清单.md` 里所有形如 `code/xxx.py`、`results/xxx.json`、`docs/xxx.md`、
`paper/B线/xxx.md`、`plans/xxx.md` 的路径都必须存在；`code/*.py` 还要能通过 `py_compile`
（只编译不执行，零成本、不触网、不调模型）。
"""
from __future__ import annotations

import py_compile
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "投稿清单.md"
PAT = re.compile(r"(?:code|results|docs|paper/B线|plans|preprint)/[A-Za-z0-9_./\-"
                 r"\u4e00-\u9fff·]+?\.(?:py|json|md|png|txt|csv)")


def main() -> int:
    text = SRC.read_text(encoding="utf-8")
    refs = sorted(set(m.group(0).strip("`（）()，,。；;") for m in PAT.finditer(text)))
    miss, badpy = [], []
    for r in refs:
        p = ROOT / r
        if not p.exists():
            miss.append(r)
        elif r.endswith(".py"):
            try:
                py_compile.compile(str(p), doraise=True)
            except Exception as e:
                badpy.append("%s (%s)" % (r, type(e).__name__))
    if "--list" in sys.argv:
        for r in refs:
            print(("  " if (ROOT / r).exists() else "✗ ") + r)
    print("引用条目 %d 个" % len(refs))
    if miss:
        print("❌ 不存在 %d 个：" % len(miss))
        for r in miss:
            print("   " + r)
    if badpy:
        print("❌ 语法不通 %d 个：" % len(badpy))
        for r in badpy:
            print("   " + r)
    if not miss and not badpy:
        print("✅ 全部存在且脚本可编译")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
