# -*- coding: utf-8 -*-
"""R1-e 口径合一校验：`audit_tier1` 的七轴 vs `gate_axes` 的对应七轴，**同一批窗口**逐轴对比。

## 为什么需要它
2026-12-02 复核发现同一份文本在三处算出不同数值（见 `code/gate_axes.py` 的模块说明）。
`§V3.3 M-A` 要求「三套口径合一」，但「合一」不能靠声明，必须能**当场量出差异为 0**。

本脚本用 L 带同样的 200 个非重叠窗口，逐轴对比两条实现路径：
  · 逐轴最大绝对差、平均绝对差；
  · 判定结论是否一致（用容差 1e-9）；
  · 不一致时按影响排序，指出哪根轴差得最多。

退出码：0 = 七轴全部一致（容差内）；1 = 仍有分叉。

用法：
    python code/check_axes_unified.py            # 200 窗口
    python code/check_axes_unified.py 400        # 换窗口数
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import audit_tier1 as A  # noqa: E402
import gate_axes as G    # noqa: E402

TOL = 1e-9


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200

    text = G.read_any(A.CORPUS)
    wins = G.sample_windows(text, n)          # 非重叠（旧 audit_tier1 是 step=400 重叠）
    # 要对比两条实现，必须喂**同一批原文**：重新按同一 step 取原文切片
    step = max(G.WIN, (len(text) - G.WIN) // (n * 2))
    chunks, i = [], 0
    while len(chunks) < n and i < len(text) - G.WIN:
        c = text[i:i + G.WIN]
        i += step
        if G.window_ok(c) and G.axes(c):
            chunks.append(c)
    print(f"对比窗口 {len(chunks)} 个（非重叠，1000 字）\n")

    axes = G.TIER1_AXES

    def table(title: str, lhs, rhs) -> int:
        print(f"\n=== {title} ===")
        print(f"{'轴':<16}{'最大绝对差':>12}{'平均绝对差':>12}{'一致?':>8}")
        worst, bad = [], 0
        for a in axes:
            diffs = []
            for c in chunks:
                o, nw = lhs(c), rhs(c)
                if o is None or nw is None:
                    continue
                diffs.append(abs(o[a] - nw[a]))
            mx, mean = (max(diffs), sum(diffs) / len(diffs)) if diffs else (0.0, 0.0)
            same = mx <= TOL
            bad += 0 if same else 1
            worst.append((mx, a))
            print(f"{a:<16}{mx:>12.6f}{mean:>12.6f}{'是' if same else '否':>8}")
        worst.sort(reverse=True)
        if worst and worst[0][0] > TOL:
            print("差异排序（前 3）：")
            for mx, a in worst[:3]:
                print(f"  {a:<16} max|Δ| = {mx:.4f}   {G.AXIS_CN.get(a, '')}")
        return bad

    # ① 现行路径必须与唯一口径完全一致（口径合一）
    bad_now = table("现行 audit_tier1.axes  vs  gate_axes.axes（要求一致）", A.axes, G.axes)

    # ② 旧实现的分叉留证（整改前实测，仅供引用，不参与判定）
    bad_old = table("已作废的 LEGACY_axes  vs  gate_axes.axes（仅留证）", A.LEGACY_axes, G.axes)

    if bad_now:
        print(f"\n!! 现行路径仍有 {bad_now}/{len(axes)} 根轴分叉 —— M-A 口径合一**未过**。")
        print("   先修实现，不得改判据（§V3.5 硬闸门）。")
        return 1
    print(f"\n现行七轴与 `gate_axes` 全部一致（容差 {TOL:g}）—— 口径合一**已过**。")
    print(f"旧实现（LEGACY_axes）曾有 {bad_old}/{len(axes)} 根轴分叉；"
          f"按它的数字得出的旧审计结论一律作废。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
