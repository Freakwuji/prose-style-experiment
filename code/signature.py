# -*- coding: utf-8 -*-
"""我的「手迹签名」：跨臂稳定的抬升项与亏欠项（带符号 z，不是绝对值）。

为什么它比 Δ 有用：Δ 把 60 维压成一个数，只说「远」；签名说「远在哪几维、方向如何、
是否各臂一致」。若各臂一致，那它就是**起草习惯**，可以做成立即执行的规则清单。

用法：python code/signature.py [--by-arm]
只读。
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import n_chars  # noqa: E402

V, MU, SD = RB.profile()
ARMS = {
    "N4(r26)": ["samples_r26"],
    "N6(r36+r38)": ["samples_r36", "samples_r38"],
    "N6-blind(r39)": ["samples_r39"],
    "N6-rule(r41)": ["samples_r41"],
}


def zs(text: str) -> list[float]:
    L = max(1, n_chars(text))
    return [(text.count(k) * 1000.0 / L - MU[i]) / (SD[i] or 1e-9)
            for i, k in enumerate(V)]


def main() -> int:
    per_arm: dict[str, list[list[float]]] = {}
    for arm, dirs in ARMS.items():
        rows = []
        for d in dirs:
            for p in sorted((ROOT / "results" / d).glob("*.md")):
                rows.append(zs(p.read_text(encoding="utf-8-sig")))
        if rows:
            per_arm[arm] = rows

    allz = [z for rows in per_arm.values() for z in rows]
    mean = [st.mean(col) for col in zip(*allz)]
    order = sorted(range(len(V)), key=lambda i: mean[i])

    print(f"样本 {len(allz)} 份，{len(per_arm)} 个臂。带符号 z（正=我用得多）\n")
    print(f"{'词':6s} {'平均z':>7s}  各臂平均 z")
    for i in order[-10:][::-1]:
        cells = "  ".join(f"{arm.split('(')[0]}{st.mean(r[i] for r in rows):+.1f}"
                          for arm, rows in per_arm.items())
        print(f"{V[i]!r:6s} {mean[i]:+7.2f}  {cells}")
    print("  ---- 亏欠（我用得比作者少）----")
    for i in order[:6]:
        cells = "  ".join(f"{arm.split('(')[0]}{st.mean(r[i] for r in rows):+.1f}"
                          for arm, rows in per_arm.items())
        print(f"{V[i]!r:6s} {mean[i]:+7.2f}  {cells}")

    def stable(i: int) -> bool:
        return all(st.mean(r[i] for r in rows) > 0.8 for rows in per_arm.values())

    over = [V[i] for i in range(len(V)) if stable(i)]
    print(f"\n跨 {len(per_arm)} 臂都 >+0.8z 的抬升项：{over}")
    print("（各臂同为正是「起草习惯」的证据；若各臂分散则是内容效应。）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
