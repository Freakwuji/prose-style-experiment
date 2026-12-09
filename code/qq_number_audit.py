# -*- coding: utf-8 -*-
"""第 13 道闸：全文小数溯源（把「抽样对账」升级为「分层全量对账」）。

    python -X utf8 code/qq_number_audit.py           # 判定，退出码即结论
    python -X utf8 code/qq_number_audit.py --list    # 列出未命中项与上下文

两层，口径不同、强度不同，**在输出里明写**，不假装一样强：

- **A 严格层（四位小数）**：正文里每一个 `x.abcd` 都必须是某个 `results/*.json` /
  `docs/literature.json` 里浮点数的 `%.4f` 写法（含 ±/绝对值变体），或在
  `docs/数字例外登记.md` 里显式登记。四位小数是本文全部**精确主张**的载体
  （Δ、CI 端点、半宽、acc），所以这一层逐位比对。
- **B 粗检层（两/三位小数）**：只做存在性粗检（同一白名单的 `%.2f`/`%.3f`），
  因为这一层多是标准化后的 SD、比值、四舍五入的转述——它的**真实来源**是
  `code/qq_paper_tables.py` 渲染时算出的派生量，不在 JSON 里。本层**不声称**逐位可追。

**不重算、不联网、不调模型**：白名单是反向从产物里长出来的，不是手写的。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN = [
    "paper/B线/main.md",
    "paper/B线/tables.md",
    "preprint/main.md",
    "preprint/tables.md",
    "docs/外审摘要-两页.md",
    "docs/cover-letter.md",
    "docs/rebuttal预案.md",
]
EXC = ROOT / "docs" / "数字例外登记.md"
STRICT = re.compile(r"(?<![\d.])\d{1,2}\.\d{4}(?![\d])")
SOFT = re.compile(r"(?<![\d.])\d{1,2}\.\d{2,3}(?![\d])")


def add_num(x: float, strict: set[str], soft: set[str]) -> None:
    for v in {x, -x, abs(x)}:
        strict.add("%.4f" % v)
        soft.add("%.2f" % v)
        soft.add("%.3f" % v)


def harvest(obj, strict: set[str], soft: set[str]) -> None:
    if isinstance(obj, dict):
        for v in obj.values():
            harvest(v, strict, soft)
    elif isinstance(obj, list):
        for v in obj:
            harvest(v, strict, soft)
    elif isinstance(obj, bool):
        pass
    elif isinstance(obj, (int, float)):
        add_num(float(obj), strict, soft)
    elif isinstance(obj, str):
        for m in re.finditer(r"(?<![\d.])\d{1,2}\.\d{2,4}(?![\d])", obj):
            add_num(float(m.group(0)), strict, soft)


def main() -> int:
    strict: set[str] = set()
    soft: set[str] = set()
    srcs = sorted((ROOT / "results").glob("*.json")) + [ROOT / "docs" / "literature.json"]
    for p in srcs:
        try:
            harvest(json.loads(p.read_text(encoding="utf-8")), strict, soft)
        except Exception:
            continue
    exc_txt = EXC.read_text(encoding="utf-8") if EXC.exists() else ""
    for m in STRICT.finditer(exc_txt):
        strict.add(m.group(0))

    bad: list[tuple[str, int, str, str]] = []
    n_strict = n_soft = n_soft_bad = 0
    for rel in SCAN:
        p = ROOT / rel
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        for m in STRICT.finditer(text):
            n_strict += 1
            tok = m.group(0)
            if tok in strict or ("-" + tok) in strict:
                continue
            ln = text[:m.start()].count("\n") + 1
            ctx = text[max(0, m.start() - 50):m.end() + 50].replace("\n", " ")
            bad.append((rel, ln, tok, ctx))
        for m in SOFT.finditer(text):
            n_soft += 1
            if m.group(0) not in soft and ("-" + m.group(0)) not in soft:
                n_soft_bad += 1

    print("源：%d 个 JSON（results/*.json + literature）⇒ 严格层白名单 %d 个写法" % (len(srcs), len(strict)))
    print("A 严格层：四位小数 %d 处，未命中 %d 处" % (n_strict, len(bad)))
    print("B 粗检层：两/三位小数 %d 处，白名单外 %d 处（本层只作粗检，不声称逐位可追）"
          % (n_soft, n_soft_bad))
    if bad:
        for rel, ln, tok, ctx in (bad if "--list" in sys.argv else bad[:25]):
            print("  ❌ %s:%d  %s   …%s…" % (rel, ln, tok, ctx) if "--list" in sys.argv
                  else "  ❌ %s:%d  %s" % (rel, ln, tok))
        print("⇒ 处理顺序：先查是否手写错（改数）→ 再查能否补 results 产物兜住 → "
              "确属派生/引用则登记进 %s" % EXC.relative_to(ROOT))
        return 1
    print("✅ 四位小数全部可追（含例外登记 %d 条）" % len([m for m in STRICT.finditer(exc_txt)]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
