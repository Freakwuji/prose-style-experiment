# -*- coding: utf-8 -*-
"""变异性 vs 系统性偏移：把同一写作者的样本拼起来算 Δ。

## 问题
单份 800–950 字的样本 Δ 落在 0.90–1.06；作者留出窗口中位 0.750。
- 若「拼长以后 Δ 明显下降」→ 惩罚主要来自短文本的抽样噪声（每千字词频抖动），
  那么 1a 的成败就是「样本够不够长」，与文笔无关。
- 若「拼长以后 Δ 几乎不动」→ 惩罚是写作者在 60 个功能词上的**系统性偏移**，
  加长只会让偏移更稳定地暴露出来，1a 对该写作者不可达。

用法：python code/probe_pooled.py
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
from batch import delta, n_chars  # noqa: E402

V, MU, SD = RB.profile()


def d(text: str) -> float:
    return delta(text, V, MU, SD)


def load(d: Path, pat: str, limit: int | None = None) -> list[tuple[str, str]]:
    out = []
    for p in sorted(d.glob(pat))[:limit]:
        out.append((p.name, p.read_text(encoding="utf-8-sig")))
    return out


def block(title: str, items: list[tuple[str, str]]) -> None:
    print(f"\n== {title} ==")
    singles = [(n, d(t), n_chars(t)) for n, t in items]
    for n, v, c in singles:
        print(f"  {n:14s} 单份 Δ {v:.3f}  （{c} 汉字）")
    joined = "\n\n".join(t for _, t in items)
    print(f"  拼起来（{n_chars(joined)} 汉字 / {len(items)} 份）Δ {d(joined):.3f}"
          f"   单份中位 {st.median([v for _, v, _ in singles]):.3f}")


def main() -> int:
    block("r26（N4 臂，800 字，30 句）",
          load(ROOT / "results" / "samples_r26", "s*n4.md", 4))
    block("r33（N4c 臂，约 900 字，30 句）",
          load(ROOT / "results" / "samples_r33", "s*n4d.md"))
    block("r27（他会话产物，字数远超臂上限）",
          load(ROOT / "results" / "samples_r27", "s*c.md", 4))
    print("\n参考：作者留出窗口中位 0.750；1a 阈值 0.885")
    return 0


if __name__ == "__main__":
    sys.exit(main())
