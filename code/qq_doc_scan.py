# -*- coding: utf-8 -*-
"""多文档口径扫描：找出仍然写着旧口径的地方（只读，先看不动手）。

    python -X utf8 code/qq_doc_scan.py            # 全仓扫描
    python -X utf8 code/qq_doc_scan.py --fixlist  # 只列会阻断的文件

扫描范围：仓库内 *.md（跳过 `_agent/`、`作品/`、`node_modules`、`.git`）。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {"_agent", ".git", "node_modules", "作品", "results", "preprint"}

# (标签, 正则, 为什么是旧口径)
PATTERNS = [
    ("旧行数", r"(?<!\d)21\s*[条行项]判据|表\s*5\s*(?:为|共|有)?\s*21\s*行|21\s*条判据", "表 5 现为 22 行"),
    ("旧来源拆分", r"预注册\s*14\s*条|事后登记\s*6\s*条|预注册\s*15\s*条\s*\+\s*事后登记\s*6", "现为预注册 15 + 事后 7"),
    ("旧三分计数", r"2\s*✅\s*/\s*13\s*❌|13\s*❌\s*/\s*5|合\s*20\s*行", "现为 2 ✅ / 14 ❌ / 6 其他，合 22 行"),
    ("P155 独立", r"三批独立生成|三批\s*独立|两批独立生成.{0,6}王晋康", "P155 与 P153 机器文本逐字相同"),
    ("ΔC 单值", r"ΔC\s*=?\s*[−\-]\s*1\.23(?!\d)", "现为均值 −1.24 / 中位 −1.02 双口径"),
    ("glm 旧行号", r"第\s*15\s*条.{0,12}glm|glm.{0,12}第\s*15\s*条", "glm 现为第 22 条"),
    ("格式服从率", r"格式服从率\s*97\.5", "97.5% 是有效答案率/截断率，不是格式服从率"),
    ("饱和闸时点", r"读数前登记的饱和闸|饱和闸.{0,6}读数前", "饱和闸登记于读数之后、结算之前"),
    ("P166 单分母", r"acc_mean`?\s*0?\.9600", "需与 585 口径并列，且注明两个分母"),
    ("旧判定量账", r"19\s*200\s*次?\s*$|共\s*8\s*个判定批", "还需并列三批后加实验（合计 23 280）"),
]


def iter_md():
    for p in ROOT.rglob("*.md"):
        parts = set(p.relative_to(ROOT).parts)
        if parts & SKIP_DIRS:
            continue
        yield p


def main() -> int:
    only_list = "--fixlist" in sys.argv
    hits: dict[str, list[tuple[str, int, str]]] = {}
    for p in iter_md():
        try:
            text = p.read_text(encoding="utf-8")
        except Exception:
            continue
        for tag, pat, why in PATTERNS:
            for m in re.finditer(pat, text):
                ln = text[:m.start()].count("\n") + 1
                hits.setdefault(tag, []).append(
                    ("%s:%d" % (p.relative_to(ROOT).as_posix(), ln), m.group(0)[:40], why))
    total = 0
    for tag, pat, why in PATTERNS:
        rows = hits.get(tag, [])
        if not rows:
            continue
        total += len(rows)
        print("\n[%s]  %d 处 —— %s" % (tag, len(rows), why))
        if not only_list:
            for where, what, _ in rows[:12]:
                print("   %-46s %s" % (where, what))
    print("\n合计 %d 处旧表述" % total)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
