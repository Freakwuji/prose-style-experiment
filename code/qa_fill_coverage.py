# -*- coding: utf-8 -*-
"""fill 片段覆盖盘点（只读，零调用）：哪些片段从未被任何臂用过。

用来回答"还有没有没试过的杠杆"——避免重复测已测过的、也避免漏掉没测的。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_metrics as Q  # noqa: E402


def main() -> int:
    src = (ROOT / "code" / "gen_pool_n19.py").read_text(encoding="utf-8")
    keys = set(re.findall(r'^\s+"([A-Za-z0-9]+)":', src, re.M))
    seen: dict[str, list[tuple[str, int]]] = {}
    for d in sorted(Q.BASE.glob("a_*")):
        if not d.is_dir():
            continue
        p = next(d.glob("*.meta.json"), None)
        if not p:
            continue
        try:
            j = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        n = len(list(d.glob("s*c*.md")))
        for f in (j.get("fill") or "").split(","):
            f = f.strip()
            if f:
                seen.setdefault(f, []).append((d.name, n))

    print("FILL 片段总数（正则从源码扫出）: %d" % len(keys))
    untested = sorted(k for k in keys if k not in seen)
    print("\n== 从未出现在任何臂 meta 里的片段（%d）==" % len(untested))
    for k in untested:
        print("   %s" % k)

    used = sorted(seen)
    print("\n== 用过的（%d）==" % len(used))
    print("   %-12s %3s %7s  %s" % ("片段", "臂数", "总份数", "示例臂"))
    for k in used:
        arms = seen[k]
        tot = sum(n for _, n in arms)
        print("   %-12s %3d %7d  %s" % (k, len(arms), tot, ",".join(a for a, _ in arms[:3])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
