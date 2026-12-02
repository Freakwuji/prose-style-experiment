# -*- coding: utf-8 -*-
"""R120：臂间排序在整篇层面是否稳定 —— r44 vs d_uneven（L，整篇、保留换行）。

窗口级此前为 d_uneven 胜 70.3%（R57/R102a）。若整篇仍约 70%，说明臂间排序对粒度稳健。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"
S44 = ROOT / "results" / "samples_r44"
S66 = ROOT / "results" / "samples_r66"


def main():
    doc = P.load()
    a = [p.read_text(encoding="utf-8")[:1300] for p in sorted(S44.glob("s*r44.md"))]
    b = [p.read_text(encoding="utf-8")[:1300] for p in sorted(S66.glob("s*du.md"))]
    n = min(len(a), len(b), 10)
    pairs = [(f"ab{i}", a[i], b[i]) for i in range(n)]
    print(f"  配对 {n}")
    P.run(doc, "R120", pairs, {"L": Q_L}, "deepseek-flash", "r44 整篇 vs d_uneven 整篇（L）")


if __name__ == "__main__":
    main()
