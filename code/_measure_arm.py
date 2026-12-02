# -*- coding: utf-8 -*-
"""量一臂的离散度轴，对照 gate-2.0 的 L 带百分位（只读，不写盘）。

用法：python code/_measure_arm.py results/samples_r25
     python code/_measure_arm.py results/samples_r26 results/samples_r7/s1e.md
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402

g = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
L = g["bands"]["L"]["values"]

OUT = ["sent_cv", "para_end_ratio", "para_end_cv", "para_end_pron%", "para_end_short10%"]


def rows(p: Path) -> list[str]:
    if p.is_file():
        return [G.read_any(p)]
    out = []
    for f in sorted(p.iterdir()):
        if f.suffix.lower() in (".md", ".txt"):
            out.append(G.read_any(f))
    return out


def main() -> int:
    for arg in sys.argv[1:]:
        p = Path(arg)
        texts = rows(p)
        print(f"\n=== {p.name}：{len(texts)} 份 ===")
        print("轴".ljust(20) + "本臂窗数".rjust(8) + " 中位".rjust(9) +
              "  L P25".rjust(9) + "  L 中位".rjust(9) + "  L P75".rjust(9) + "  判定")
        for k in OUT:
            vals = []
            for t in texts:
                for w in G.sample_windows(t, 99):
                    vals.append(w[k])
            if not vals:
                print(k.ljust(20) + "  无可用窗口")
                continue
            med = G.pct(vals, .5)
            p25, p75 = G.pct(L[k], .25), G.pct(L[k], .75)
            band = "带内" if p25 <= med <= p75 else ("低于带" if med < p25 else "高于带")
            print(k.ljust(20) + str(len(vals)).rjust(8) + f"{med:9.2f}" +
                  f"{p25:9.2f}{G.pct(L[k], .5):9.2f}{p75:9.2f}   {band}")
        # 段末<10字：每段末句是否 ≤10 字（这是判者最容易看到的破绽）
    return 0


if __name__ == "__main__":
    sys.exit(main())
