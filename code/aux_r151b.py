# -*- coding: utf-8 -*-
"""辅助侧 R151b：只把唯一「语法完好」的操纵（补 3 个缺的「着」）扩到 n=9 反向读数。

deD / deAll 两个臂因机械删顶针产生病句（已列出 9 处），读数作废，不再扩样。
本臂：s2 原文（含 3 处缺「着」，749 字） vs 补「着」版（752 字，语法完好）。
3 次 → 9 次反向读数；因 A/A=100% 默认 A，只有「原在 B 位」的那一半携带信息。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r151.json"
H = P.FRAMES["H"]
RAW = (ROOT / "results/samples_r97/s2n12.md").read_text(encoding="utf-8")
FIX = (ROOT / "results/samples_r151/s2_deA.md").read_text(encoding="utf-8")


def main() -> None:
    doc = P.load()
    pairs = [(f"s2|deA|r{rep}", RAW, FIX) for rep in range(9)]
    P.run(doc, "R151C", pairs, {"H": H}, "deepseek-flash", "左臂=R101 原（缺 3 个「着」）")


if __name__ == "__main__":
    main()
