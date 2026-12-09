# -*- coding: utf-8 -*-
"""多文档口径闸（第 10 道）：现行对外文档里不得残留旧口径。

    python -X utf8 code/qq_doc_check.py

只扫**现行文档**（正文/表/预印本/投稿包/PROJECT）。历史记录（`plans/`、`docs/review-*`、
`docs/redteam-*`、`协作/`）按设计保留旧数字——它们是当时的快照，改它们等于篡改记录。
每条规则可带 `allow`（命中该正则则不报），用于「旧数只作为对照出现」的行。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

LIVE = [
    "paper/B线/main.md",
    "paper/B线/tables.md",
    "preprint/main.md",
    "preprint/tables.md",
    "preprint/README_复现.md",
    "docs/cover-letter.md",
    "docs/投稿清单.md",
    "docs/rebuttal预案.md",
    "docs/待批实验清单.md",
    "docs/外审摘要-两页.md",
    "docs/trace.md",
    "PROJECT.md",
]

# (标签, 正则, allow 正则或 None, 现值说明)
RULES = [
    ("表 5 行数", r"(?<!\d)21\s*条判据|表\s*5\s*(?:共|为|有)?\s*\*{0,2}21\s*行|21\s*条里过"
                 r"|表\s*5[（(]\s*20\s*行|表\s*5\s*(?:共|为|有)\s*\*{0,2}20\s*行",
     None, "表 5 现为 22 行"),
    ("来源拆分", r"预注册\s*14\s*条|预注册\s*\*{0,2}14\*{0,2}(?!\d)|事后登记\s*6\s*条|事后\s*6\b",
     r"当时实为|现值为|旧|原文|误|此前", "预注册 15 + 事后 7"),
    ("三分计数", r"2\s*✅\s*/\s*13\s*❌|13\s*❌\s*/\s*5|合\s*20\s*行|20\s*行，\s*2\s*✅"
                 r"|2\s*/\s*13\s*/\s*5",
     None, "2 ✅ / 14 ❌ / 6 其他，合 22 行"),
    ("glm 行号", r"第\s*15\s*条[^。\n]{0,12}并入\s*glm",
     None, "glm 现为第 22 条"),
    ("ΔC 单值", r"ΔC\s*(?:=|\s)?\s*[−\-]\s*1\.23(?!\d)",
     r"均值\s*[−\-]?\s*1\.24|中位\s*[−\-]\s*1\.02|落成可核产物|改为|原文", "均值 −1.24 / 中位 −1.02"),
    ("P166 单分母", r"acc_mean`?\s*0?\.9600",
     r"585|0\.9845|600\s*分母|有效\s*585", "须与 585 口径并列"),
    ("格式服从率", r"格式服从率\s*97\.5", r"旧|误标|原文", "97.5% 不是格式服从率"),
    ("饱和闸时点", r"饱和闸[^。\n]{0,8}读数前|读数前[^。\n]{0,8}饱和闸",
     r"不是读数前|后来|改为", "登记于读数之后、结算之前"),
    ("P155 独立", r"三批独立生成|三批\s*独立\s*生成|三批\s*独立\s*复现",
     r"不是|并非|曾|旧|原文", "P155 与 P153 机器文本逐字相同"),
    ("判定量账", r"共\s*8\s*个判定批\s*(?:⇒|，)?\s*19\s*200\s*次。?$",
     None, "另有三批后加实验，合计 23 280"),
]


def main() -> int:
    bad = []
    for rel in LIVE:
        p = ROOT / rel
        if not p.exists():
            bad.append((rel, 0, "文件缺失"))
            continue
        text = p.read_text(encoding="utf-8")
        for tag, pat, allow, want in RULES:
            for m in re.finditer(pat, text):
                ln = text[:m.start()].count("\n") + 1
                seg = text[max(0, m.start() - 160):m.end() + 160]
                if allow and re.search(allow, seg):
                    continue
                bad.append(("%s:%d" % (rel, ln), tag, "%r ⇒ 应为 %s" % (m.group(0)[:30], want)))
    if bad:
        print("❌ 现行文档里仍有 %d 处旧口径：" % len(bad))
        for where, tag, msg in bad[:40]:
            print("   %-34s [%s] %s" % (where, tag, msg))
        return 1
    print("✅ 现行文档口径一致（%d 个文件 × %d 条规则）" % (len(LIVE), len(RULES)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
