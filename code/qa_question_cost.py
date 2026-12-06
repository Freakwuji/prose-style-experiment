# -*- coding: utf-8 -*-
"""`plans/443`：**"每场景一道题"的代价** —— Q=1 时场景级读数的 SE/MDE 是多少？零调用。

σ 一律从 `qa_varc.components` 取（唯一出口，`plans/423`），本脚本只做算术：
SE_now = √(sb² + se²/n)，MDE = 2.8·SE，跨场景 MDE_cross = 2.8·√(2·SE_now²)。

用法：python -X utf8 code/qa_question_cost.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_varc as V      # noqa: E402

N = 120                  # 每场景每题的稿数（当前设计）
KEYS = [("strict", "严格率"), ("clean", "干净稿"), ("len", "长度门"), ("O3c", "O3c 轴")]


def main() -> int:
    # 缓存特征，避免 components 反复重算（公式仍走 qa_varc，不另写一遍）
    cache = {}
    real = V.cell_values

    def cached(tag, scene, key):
        k = (tag, scene, key)
        if k in cache:
            return cache[k]
        cache[k] = real(tag, scene, key)
        return cache[k]

    V.cell_values = cached

    out = {}
    print("%-8s %8s %8s %8s %9s %9s %11s %10s" %
          ("量", "σ_场景", "σ_题面", "σ_稿", "SE_now", "MDE_now", "MDE_cross", "判"))
    for key, name in KEYS:
        c = V.components(key)
        # qa_varc 对"率"返回的是**比例**（0–1），对连续量返回原单位 ⇒ 率要 ×100 才是 pp
        K_ = 100.0 if key in ("strict", "clean", "len") else 1.0
        sa, sb, se = c["sa"] * K_, c["sb"] * K_, c["se"] * K_
        se_now = math.sqrt(sb ** 2 + se ** 2 / N)
        mde_now = 2.8 * se_now
        mde_cross = 2.8 * math.sqrt(2 * se_now ** 2)
        unit = "pp" if key in ("strict", "clean", "len") else "点"
        print("%-8s %8.2f %8.2f %8.2f %9.2f %9.2f %11.2f %10s" %
              (name, sa, sb, se, se_now, mde_now, mde_cross, unit))
        out[key] = dict(sa=sa, sb=sb, se=se, se_now=se_now, mde_now=mde_now,
                        mde_cross=mde_cross, unit=unit, by_scene=c["scene_vals"])

    print("\n—— Q 从 1 到 8 时，场景级 SE 怎么变（严格率）——")
    sb, se = out["strict"]["sb"], out["strict"]["se"]
    for q in (1, 2, 3, 4, 6, 8):
        se_q = math.sqrt(sb ** 2 / q + se ** 2 / (q * N))
        print("  Q=%d：SE %.2fpp  MDE_cross %.2fpp" % (q, se_q, 2.8 * math.sqrt(2 * se_q ** 2)))

    print("\n—— `plans/437` 的跨场景差，逐条与 MDE_cross 比（严格率）——")
    mc = out["strict"]["mde_cross"]
    pairs = [("s1 6.5% vs s3 20.0%", 20.0 - 6.5), ("s1 vs s2 14.2%", 14.2 - 6.5),
             ("s4 13.3% vs s3 20.0%", 20.0 - 13.3), ("s2 14.2% vs s3 20.0%", 20.0 - 14.2)]
    for lab, d in pairs:
        print("  %-22s Δ%5.1fpp  vs MDE_cross %.1fpp ⇒ %s"
              % (lab, d, mc, "可区分" if d > mc else "**不可区分**"))

    # 判据
    sb_c, se_c = out["strict"]["sb"], out["strict"]["se"] / math.sqrt(N)
    print("\n—— 判据 ——")
    print("J1（MDE_cross > 13.5pp）：%.1f ⇒ %s" % (mc, "成立" if mc > 13.5 else "**未成立**"))
    print("J2（题面贡献 > 稿贡献）：σ_题面 %.2f vs σ_稿/√n %.2f ⇒ %s"
          % (sb_c, se_c, "成立" if sb_c > se_c else "**未成立**"))
    q3 = 3
    se3 = math.sqrt(sb_c ** 2 / q3 + se_c ** 2 / q3)
    print("J3（Q≥3 时 MDE_cross < 10pp）：Q=3 ⇒ %.1fpp ⇒ %s"
          % (2.8 * math.sqrt(2 * se3 ** 2), "成立" if 2.8 * math.sqrt(2 * se3 ** 2) < 10 else "**未成立**"))
    mde_o3 = out["O3c"]["mde_cross"]
    print("J4（O3c 的 MDE_cross < 严格率的一半）：%.2f vs %.2f ⇒ %s"
          % (mde_o3, mc / 2, "成立" if mde_o3 < mc / 2 else "**未成立**"))

    (ROOT / "results" / "qa_question_cost.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_question_cost.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
