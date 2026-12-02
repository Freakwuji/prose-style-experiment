# -*- coding: utf-8 -*-
"""量 r28 摘录的**段落结构**（总长已被控制为 480 汉字，这里看剩下什么没控住）。

用法：python code/_excerpt_structure.py results/excerpts_r28
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402

ARMS = {"r28·d": "_d", "r28·q": "_q", "r28·g": "_g", "r27·t": "ref"}


def arm_of(name: str, text: str) -> str:
    return "?"


def metrics(t: str) -> dict:
    paras = [p.strip() for p in t.replace("\r\n", "\n").split("\n") if p.strip()]
    plen = [len(G.CJK.findall(p)) for p in paras] or [0]
    ends = []
    for p in paras:
        ss = [x for x in G.SENT.split(p) if x.strip()]
        if ss:
            ends.append(len(G.CJK.findall(ss[-1])))
    return {"段数": len(paras), "段均长": sum(plen) / len(plen),
            "最长段": max(plen), "段末句长中位": G.pct(ends, .5) if ends else 0,
            "总字": len(G.CJK.findall(t))}


def main() -> int:
    d = Path(sys.argv[1])
    groups: dict[str, list[dict]] = {}
    for f in sorted(d.glob("*.md")):
        # 文件名 r28_<tag><nn>_<0新|1参照>.md
        m = re.match(r"r28_([dqg])(\d+)_(\d)", f.stem)
        if not m:
            continue
        arm = {"d": "r28·d", "q": "r28·q", "g": "r28·g"}[m.group(1)]
        if m.group(3) == "1":
            arm = "r27·t"
        groups.setdefault(arm, []).append(metrics(G.read_any(f)))
    keys = ["总字", "段数", "段均长", "最长段", "段末句长中位"]
    print(f"{'臂':<9}{'n':>3}" + "".join(f"{k:>12}" for k in keys))
    for arm, rows in groups.items():
        cells = []
        for k in keys:
            v = G.pct([r[k] for r in rows], .5)
            cells.append(f"{v:12.1f}")
        print(f"{arm:<9}{len(rows):>3}" + "".join(cells))
    print("\n注意：总字已全为 480（R6 就控制了）。要看的是**段数与段均长**是否在两臂间有系统差。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
