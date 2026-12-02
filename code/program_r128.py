# -*- coding: utf-8 -*-
"""R128（零 API）：逐条复测证据 —— R123 的低分真人段，在 R124 重测里得了几分？"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402


def main():
    doc = P.load()
    print("  真人段：R123 → R124")
    flips = 0
    for i in range(14):
        a = P.get(doc, "R123", f"real_刘|{i}")
        b = P.get(doc, "R124", f"real_刘|{i}")
        sa = a.get("score") if isinstance(a, dict) else None
        sb = b.get("score") if isinstance(b, dict) else None
        if sa is None or sb is None:
            continue
        low = sa <= 5
        moved = " ★低分回弹" if low and sb >= 7 else (" ★低分复现" if low and sb <= 5 else "")
        flips += 1 if low and sb >= 7 else 0
        print(f"    #{i:<2} {sa} → {sb}{moved}")
    print(f"\n  低分段（≤5 分）在重测中回弹的个数：{flips}")


if __name__ == "__main__":
    main()
