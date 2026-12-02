# -*- coding: utf-8 -*-
"""辅助侧：从 results/aux_r150.json 离线复算（缓存是权威来源，不用脚本即时日志）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return (max(0.0, c - h), min(1.0, c + h))


def main() -> None:
    doc = json.loads((ROOT / "results" / "aux_r150.json").read_text(encoding="utf-8"))
    for rnd in ("R150AA", "R150F", "R150W"):
        rows = {k: v for k, v in doc["data"].get(rnd, {}).items() if isinstance(v, dict)}
        picks = [v.get("pick") for v in rows.values()]
        n = sum(1 for p in picks if p in ("A", "B"))
        bad = len(picks) - n
        print(f"\n== {rnd} == 记录 {len(rows)}，有效 n={n}，失败/空 {bad}")
        if rnd == "R150AA":
            a = picks.count("A")
            lo, hi = wilson(a, n)
            print(f"  同文对照：选 A {a}/{n} = {a / n:.1%}  Wilson95% [{lo:.1%}, {hi:.1%}]"
                  f"  p(偏离50%)={binomtest(a, n, .5).pvalue:.4f}")
            continue
        # 左臂 = 真人；AB=真人当 A，BA=真人当 B
        ab = [(k, v) for k, v in rows.items() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
        ba = [(k, v) for k, v in rows.items() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
        ra = sum(1 for _, v in ab if v["pick"] == "A")      # 真人(在 A 位)胜
        rb = sum(1 for _, v in ba if v["pick"] == "B")      # 真人(在 B 位)胜
        real = ra + rb
        lo, hi = wilson(real, n)
        print(f"  真人 A 位胜 {ra}/{len(ab)}｜真人 B 位胜 {rb}/{len(ba)}｜合计 {real}/{n} = {real / n:.1%}"
              f"  Wilson95% [{lo:.1%}, {hi:.1%}]")
        print(f"  → R101 胜 {n - real}/{n} = {(n - real) / n:.1%}，p={binomtest(n - real, n, .5, alternative='greater').pvalue:.2e}")
        print(f"  分侧一致性：AB={ra}/{len(ab)}，BA={rb}/{len(ba)}（0/0 表示两向都不利于真人）")
        grp = {}
        for k, v in rows.items():
            g = k.split("|")[0].split("r")[0]
            g = g[:2]
            grp.setdefault(g, []).append(v.get("pick"))
        for g, ps in sorted(grp.items()):
            print(f"    {g}: " + " ".join(str(x) for x in ps))


if __name__ == "__main__":
    main()
