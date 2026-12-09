# -*- coding: utf-8 -*-
"""`plans/xxx` 引用核对：正文/表格/文档里点到的每个 plan 都必须落得到文件。

    python -X utf8 code/qq_plans_check.py           # 核 + 报告
    python -X utf8 code/qq_plans_check.py --list    # 只列引用

判定规则（宽松但可判）：
1. `plans/465-xxx.md` 这类**全名**：文件必须存在；
2. `plans/465` 这类**编号简称**：`plans/465*.md` 命中一个即可（正文惯例就是简称）；
3. `plans/476-补充二` 这类**号+后缀**：先试全名，再试 `plans/476-补充二*.md`；
4. `plans/471/472` 这种**并列写法**：拆成两个编号分别核。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = [
    "paper/B线/main.md",
    "paper/B线/tables.md",
    "docs/cover-letter.md",
    "docs/投稿清单.md",
    "docs/rebuttal预案.md",
    "docs/待批实验清单.md",
    "docs/trace.md",
    "preprint/main.md",
    "PROJECT.md",
]
PAT = re.compile(r"plans/[A-Za-z0-9_\u4e00-\u9fff.·\-/]+")


def resolve(tok: str) -> tuple[str, str]:
    """返回 (状态, 说明)：状态 ∈ ok / prefix / broken。"""
    plans = ROOT / "plans"
    # 并列写法 plans/471/472、plans/453/454/456 → 拆成多个编号分别核
    if re.fullmatch(r"plans/\d+(?:/\d+)+", tok):
        parts = tok.split("/")[1:]
        miss = [p for p in parts if not any(plans.glob(p + "*"))]
        return ("ok" if not miss else "broken",
                "拆为 " + "+".join(parts) + ("；缺 " + ",".join(miss) if miss else ""))
    raw = tok[len("plans/"):]
    for cand in (raw, raw.rstrip("/")):
        p = plans / cand
        if p.suffix and p.exists():          # 带扩展名（.md/.txt/...）就按全名核
            return ("ok", p.name)
    hits = sorted(plans.glob(raw + "*.md"))
    if len(hits) == 1:
        return ("prefix", hits[0].name)
    if len(hits) > 1:
        return ("ok", "前缀命中 %d 个（%s 等）" % (len(hits), hits[0].name[:24]))
    return ("broken", "plans/%s*.md 无命中" % raw)


def main() -> int:
    rows, seen = [], {}
    for rel in SRC:
        p = ROOT / rel
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        for m in PAT.finditer(text):
            tok = m.group(0).rstrip("。，、；：)）`*|")
            ln = text[:m.start()].count("\n") + 1
            st, why = resolve(tok)
            seen.setdefault(tok, (st, why))
            rows.append((rel, ln, tok, st, why))
    broken = [r for r in rows if r[3] == "broken"]
    if "--list" in sys.argv:
        for tok, (st, why) in sorted(seen.items()):
            print("%-42s %-7s %s" % (tok, st, why))
    print("引用 %d 处 / 去重 %d 个 / 坏引用 %d 处" % (len(rows), len(seen), len(broken)))
    if broken:
        for rel, ln, tok, _st, why in broken[:30]:
            print("  ❌ %s:%d  %s  → %s" % (rel, ln, tok, why))
        return 1
    print("✅ 全部解析到 plans/ 下的真实文件（含编号简称）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
