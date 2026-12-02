# -*- coding: utf-8 -*-
"""双目标计：一次只报两个数——1b 通过轴数 与 同长 Δ 百分位。

用法：python code/dualgate.py samples_r76        # 目录名（相对 results/）
判定口径（§24）：1b 不许掉到 12 以下；在此前提下压 Δ 百分位。

为了不与既有实现分叉，这里直接调用 gate1b.py 与 deltaonly.py，只汇总它们的结果。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
sys.stdout.reconfigure(encoding="utf-8")


def run(args: list[str]) -> str:
    p = subprocess.run([sys.executable] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=str(ROOT))
    return (p.stdout or "") + (p.stderr or "")


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    d = RES / sys.argv[1] if not Path(sys.argv[1]).is_absolute() else Path(sys.argv[1])
    files = sorted(d.glob("*.md"))
    if not files:
        print("没有样本：", d)
        return 1

    g = run(["code/gate1b.py", d.name])
    m = re.search(r"1b 通过 (\d+)/13", g)
    n1b = m.group(1) if m else "?"

    dl = run(["code/deltaonly.py"] + [str(f) for f in files])
    rows = re.findall(r"(\S+\.md): 汉字 (\d+)\s+Δ ([\d.]+)\s+百分位 ([\d.]+)%", dl)

    print(f"{d.name}")
    print(f"  1b 通过 {n1b}/13 轴（判据：KS p>0.05 且中位落 P25–P75）")
    for name, n, dv, pc in rows:
        print(f"  {name:12s} 汉字 {n:>4s}  Δ {dv}  百分位 {pc:>5s}%")
    if rows:
        pcs = [float(r[3]) for r in rows]
        print(f"  Δ 百分位 中位 {sorted(pcs)[len(pcs) // 2]:.1f}%")
    print("  目标：1b ≥12/13 且 Δ 百分位 ≤65（§24.5 前沿判定）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
