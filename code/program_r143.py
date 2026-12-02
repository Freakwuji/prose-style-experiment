# -*- coding: utf-8 -*-
"""R143：glm vs deepseek-flash 的配对法复核（L 问句，双向 × 2 次重复 = 24 次）。

打分法说 glm 72 > deepseek 62（10 分），但 v3.14 禁止用打分排序臂；
本实验用对句序敏感的配对法确认这是不是真的。
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r105 import Q_L  # noqa: E402

S109 = ROOT / "results" / "samples_r109"
S142 = ROOT / "results" / "samples_r142"


def cut(t: str, n: int = 1200) -> str:
    t = t.strip()
    if len(t) <= n:
        return t
    k = t.rfind("。", 0, n)
    return t[:k + 1] if k > n // 2 else t[:n]


def main():
    ds = [cut(p.read_text(encoding="utf-8")) for p in sorted(S109.glob("base_*.md"))]
    gl = [cut(p.read_text(encoding="utf-8")) for p in sorted(S142.glob("glm_*.md"))]
    n = min(len(ds), len(gl))
    doc = P.load()
    lw = tot = 0
    print(f"  配对 {n} 组 × 2 序 × 2 次")
    for i in range(n):
        for order in ("AB", "BA"):
            x, y = (ds[i], gl[i]) if order == "AB" else (gl[i], ds[i])
            for rep in range(2):
                k = f"gd|{i}|{order}|{rep}"
                v = P.get(doc, "R143", k)
                if v is None:
                    v = P.letter(P.ask(f"{Q_L}\n\n【A】\n{x}\n\n【B】\n{y}"))
                    P.put(doc, "R143", k, {"pick": v})
                    time.sleep(0.8)
                pick = v["pick"] if isinstance(v, dict) else v
                if pick in ("A", "B"):
                    tot += 1
                    lw += (pick == "A") if order == "AB" else (pick == "B")
    print(f"  deepseek-flash 胜率：{lw}/{tot} = {lw/max(tot,1):.1%}（glm 胜 {1-lw/max(tot,1):.1%}）")


if __name__ == "__main__":
    main()
