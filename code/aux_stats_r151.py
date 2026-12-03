# -*- coding: utf-8 -*-
"""辅助侧：R151 离线复算（含「近同文对照」诊断）。

关键诊断：deA 臂只给 s2 补了 3 个「着」，与原版仅差 3 字——若判者在该臂上也表现出
与 deAll 臂同量级的「偏好」，说明这些读数是位置默认在驱动，而非内容。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def wilson(k: int, n: int, z: float = 1.96):
    if not n:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** .5) / d
    return (max(0., c - h), min(1., c + h))


def main() -> None:
    doc = json.loads((ROOT / "results" / "aux_r151.json").read_text(encoding="utf-8"))
    aa = [v["pick"] for v in doc["data"].get("R151AA", {}).values() if isinstance(v, dict)]
    print(f"A/A 同文（清洗版）：A={aa.count('A')}/{len(aa)}")

    rows = {k: v for k, v in doc["data"].get("R151C", {}).items() if isinstance(v, dict)}
    print(f"R151C 记录 {len(rows)}")
    arms = {}
    for k, v in rows.items():
        parts = k.split("|")
        arm = f"{parts[0]}|{parts[1]}"
        arms.setdefault(arm, []).append(v)

    tot_w = tot_n = 0
    for arm, vs in sorted(arms.items()):
        ab = [v for v in vs if v.get("left_is_A") and v.get("pick") in ("A", "B")]
        ba = [v for v in vs if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
        w_ab = sum(1 for v in ab if v["pick"] == "A")   # 原在 A 位时获胜
        w_ba = sum(1 for v in ba if v["pick"] == "B")   # 原在 B 位时获胜
        n = len(ab) + len(ba)
        tot_w += w_ab + w_ba
        tot_n += n
        est = (w_ab + w_ba) / n if n else 0
        lo, hi = wilson(w_ab + w_ba, n)
        print(f"  {arm:12s} 原@A位 {w_ab}/{len(ab)}  原@B位 {w_ba}/{len(ba)}  "
              f"合计 {w_ab + w_ba}/{n}={est:.0%} CI[{lo:.0%},{hi:.0%}]")

    lo, hi = wilson(tot_w, tot_n)
    print(f"\n总计：原（含缺陷）胜 {tot_w}/{tot_n} = {tot_w / tot_n:.1%}  Wilson95% [{lo:.1%}, {hi:.1%}]"
          f"  p(≠50%)={binomtest(tot_w, tot_n, .5).pvalue:.4f}")
    print("⇒ 若 CI 覆盖 50%：去除缺陷**没有**显著降低判者对 R101 的偏好 ⇒ 顶针/缺「着」不是判者偏好的来源。")


if __name__ == "__main__":
    main()
