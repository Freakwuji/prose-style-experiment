# -*- coding: utf-8 -*-
"""检查 (src, out) 目录是否为逐份对应的修复关系（同名文件内容是否同源）。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent


def head(p: Path, n: int = 60) -> str:
    return "".join(p.read_text(encoding="utf-8-sig").split())[:n]


def main() -> int:
    for src, out in [("v4", "bc_sent58"), ("r60b", "bc_sent60b"), ("r64s4", "bc_sent64s4"),
                     ("r66c", "bc_sent66c")]:
        a, b = ROOT / "results" / "pool_n19" / src, ROOT / "results" / "pool_n19" / out
        pairs = [(p, b / p.name) for p in sorted(a.glob("*.md")) if (b / p.name).exists()]
        if not pairs:
            print("%-10s → %-14s 无配对" % (src, out))
            continue
        same, samp = 0, []
        for p, q in pairs:
            h1, h2 = head(p), head(q)
            # 修复只改局部：前 20 字应一致
            if h1[:20] == h2[:20]:
                same += 1
            elif len(samp) < 3:
                samp.append((p.name, h1[:30], h2[:30]))
        print("%-10s → %-14s 配对 %3d ｜ 前20字一致 %3d（%.0f%%）"
              % (src, out, len(pairs), same, 100.0 * same / len(pairs)))
        for nm, h1, h2 in samp:
            print("     %-16s src=%s…  out=%s…" % (nm, h1, h2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
