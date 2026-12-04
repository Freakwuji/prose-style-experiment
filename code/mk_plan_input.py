# -*- coding: utf-8 -*-
"""为"改写计划"派单生成输入：把一篇正文切成**编号句子表**。

动机（`plans/207d` §一、`plans/207f`）：agent 任务一旦要求"数字长/数句数"就耗尽上下文，
20 次派单 0 合格。所以把算术挪到脚本侧，让 agent 只输出一份**小体积计划**：
  - `rewrite`: {"句号": "改写后的句子"}
  - `merge`:   [[a, b], ...]  把相邻两原始句用逗号连成一句
脚本负责执行、计数、报数。

用法：
  python -X utf8 code/mk_plan_input.py --src results/gen_v9/q --dst results/plan_in
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CJK = re.compile(r"[\u4e00-\u9fff]")
ENDS = "。！？…"


def split_keep(para: str) -> list[str]:
    out, buf = [], ""
    for ch in para:
        buf += ch
        if ch in ENDS:
            out.append(buf)
            buf = ""
    if buf.strip():
        out.append(buf)
    return [x for x in out if CJK.search(x)]


def n(s: str) -> int:
    return len(CJK.findall(s))


def main() -> int:
    src = ROOT / (sys.argv[sys.argv.index("--src") + 1] if "--src" in sys.argv
                  else "results/gen_v9/q")
    dst = ROOT / (sys.argv[sys.argv.index("--dst") + 1] if "--dst" in sys.argv
                  else "results/plan_in")
    dst.mkdir(parents=True, exist_ok=True)
    for p in sorted(src.glob("*.md")):
        paras = [x for x in p.read_text(encoding="utf-8").split("\n") if x.strip()]
        lines, k = [], 0
        for pi, para in enumerate(paras, 1):
            lines.append("【第%d段】" % pi)
            for s in split_keep(para):
                lines.append("  #%02d (%d字) %s" % (k, n(s), s))
                k += 1
            lines.append("")
        head = ("以下是 %s 的正文句子表，共 %d 句（编号 #00–#%02d）、%d 段。\n"
                "请只读这张表，不要读别的文件。\n\n" % (p.stem, k, k - 1, len(paras)))
        (dst / (p.stem + ".txt")).write_text(head + "\n".join(lines), encoding="utf-8", newline="")
        print("%s → %d 句 / %d 段" % (p.stem, k, len(paras)))
    print("→ %s" % dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
