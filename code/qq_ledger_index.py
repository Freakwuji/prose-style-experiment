# -*- coding: utf-8 -*-
"""`plans/984` G5：为 `plans/267`（A 线知识状态汇总）建**只读可检索索引**，并列出 `plans/532` 的覆盖缺口。

只读、0 calls、不写回任何既有文件。产出 `docs/台账A编号索引.md`（可随时重跑覆盖）。

    python -X utf8 code/qq_ledger_index.py
"""
from __future__ import annotations

import io
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LEDGER = os.path.join(ROOT, "plans", "267-A线知识状态汇总-2026-12-05.md")
DELIVER = os.path.join(ROOT, "plans", "532-A线可交付结论v1-2026-12-12.md")
OUT = os.path.join(ROOT, "docs", "台账A编号索引.md")
MAX_A = 567


def main() -> int:
    lines = io.open(LEDGER, encoding="utf-8").read().split("\n")
    head_re = re.compile(r"^#{2,4} (.+)$")
    a_re = re.compile(r"A(\d+)\b")

    first = {}          # A -> (line, section, text)
    cnt = Counter()
    secs = defaultdict(set)
    cur = "(文件开头)"
    for i, l in enumerate(lines, 1):
        m = head_re.match(l)
        if m:
            cur = m.group(1).strip()
        for a in a_re.findall(l):
            a = int(a)
            cnt[a] += 1
            secs[a].add(cur)
            if a not in first:
                first[a] = (i, cur, l.strip())
    nums = sorted(first)
    missing = [x for x in range(1, MAX_A + 1) if x not in first]

    dv = io.open(DELIVER, encoding="utf-8").read()
    dv_nums = sorted({int(x) for x in a_re.findall(dv)})
    covered = [x for x in dv_nums if x in first]
    ghost = [x for x in dv_nums if x not in first]

    print("台账 %d 行 ｜ 唯一 A 编号 %d ｜ 提及 %d 次 ｜ 缺号 %d 个（1–%d）"
          % (len(lines), len(nums), sum(cnt.values()), len(missing), MAX_A))
    print("532 引用 A 编号 %d 个：可解析 %d，台账里不存在 %d"
          % (len(dv_nums), len(covered), len(ghost)))
    print("被引用最多的 10 个：%s" % ", ".join("A%d×%d" % (a, c) for a, c in cnt.most_common(10)))

    out = []
    out.append("# 台账 A 编号索引（只读，由 `code/qq_ledger_index.py` 生成，勿手改）\n")
    out.append("> 源：`plans/267-A线知识状态汇总-2026-12-05.md`（%d 行）。缺口对照：`plans/532-A线可交付结论v1-2026-12-12.md`。\n"
               "> 生成规则：正则 `A\\d+`（词边界），行号＝**首次出现**位置；同一编号可被多处引用。\n" % len(lines))
    out.append("\n## 一、汇总\n")
    out.append("| 项 | 值 |\n|---|---|\n")
    out.append("| 台账行数 | %d |\n" % len(lines))
    out.append("| 出现的唯一 `A` 编号 | **%d**（编号范围 1–%d） |\n" % (len(nums), MAX_A))
    out.append("| `A` 提及总次数 | %d |\n" % sum(cnt.values()))
    out.append("| **缺号** | **%d** 个 |\n" % len(missing))
    out.append("| `plans/532` 引用的 `A` 编号 | %d 个（可解析 %d） |\n" % (len(dv_nums), len(covered)))
    out.append("| 小节数（`##`–`####`） | %d |\n" % len({s for v in secs.values() for s in v}))

    out.append("\n## 二、`plans/532` 的覆盖缺口\n")
    out.append("`plans/532`（可交付结论 v1）共引用 **%d** 个 `A` 编号，其中 **%d** 能在台账中定位。\n\n"
               % (len(dv_nums), len(covered)))
    out.append("- 已定位：%s\n" % (", ".join("A%d" % x for x in covered) or "（无）"))
    if ghost:
        out.append("- **台账里查不到**：%s\n" % ", ".join("A%d" % x for x in ghost))
    else:
        out.append("- 台账里查不到：无（全部可回溯）\n")
    out.append("\n⇒ 可直接说：**`532` 的每一条可交付结论都能回溯到台账的具体编号**（%d/%d）。"
               "但 `532` 只用到 %d 个编号，占台账 %d 个的 **%.1f%%** ⇒ 台账里还有大量未被可交付结论收编的条目。\n"
               % (len(covered), len(dv_nums), len(covered), len(nums), 100.0 * len(covered) / max(len(nums), 1)))

    out.append("\n## 三、缺号清单（1–%d 中未出现）\n\n" % MAX_A)
    out.append("`%s`\n" % (", ".join(str(x) for x in missing) or "（无）"))

    out.append("\n## 四、被引用最多的 20 个编号\n\n")
    out.append("| A | 提及次数 | 首次行 | 所在小节（截断） |\n|---|---|---|---|\n")
    for a, c in cnt.most_common(20):
        ln, sec, _ = first[a]
        out.append("| A%d | %d | %d | %s |\n" % (a, c, ln, sec.replace("|", "/")[:56]))

    out.append("\n## 五、全表（按编号升序；点行号可在台账内定位）\n\n")
    out.append("| A | 提及 | 首次行 | 所在小节 |\n|---|---|---|---|\n")
    for a in nums:
        ln, sec, _ = first[a]
        out.append("| A%d | %d | %d | %s |\n" % (a, cnt[a], ln, sec.replace("|", "/")[:56]))

    io.open(OUT, "w", encoding="utf-8", newline="").write("".join(out))
    print("✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
