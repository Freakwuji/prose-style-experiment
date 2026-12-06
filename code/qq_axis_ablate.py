"""仪器分解：人类作者可分性由哪个轴承担？（留一轴消融）

背景：同一批人类文本，
- 语料自带分块（整篇分散）⇒ 作者两两 AUC **0.794/0.831/0.841**（均值 0.822）；
- 我从文件**开头**取的窗口 ⇒ **0.926/0.996/0.996**（均值 0.973）。
两者特征均值相近（除 O3c 58.1 vs 46.8），差异不该这么大 ⇒ 查是哪个轴在放大。
"""
from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_author_auc import half_auc  # noqa: E402

AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
WIN = ROOT / "results" / "qq_human_win_feats.json"


def main() -> int:
    w = json.loads(WIN.read_text(encoding="utf-8"))
    data = {a: np.array(v, float) for a, v in w.items()}
    pairs = list(combinations(data, 2))

    def run(idx: list[int]) -> float:
        vals = [half_auc(data[a][:, idx], data[b][:, idx], 30, seed=71) for a, b in pairs]
        return float(np.mean(vals))

    full = run(list(range(len(AX))))
    print("=== 留一轴消融（我的开头窗口，均值 AUC）===")
    print("%-16s %8s %8s" % ("配置", "均值AUC", "变化"))
    print("%-16s %8.4f %8s" % ("全 7 轴", full, "—"))
    for i, a in enumerate(AX):
        idx = [j for j in range(len(AX)) if j != i]
        v = run(idx)
        print("%-16s %8.4f %+8.4f" % ("去掉 " + a, v, v - full))
    print("\n参照：语料块口径 0.822 ｜ 我的窗口全 7 轴 %.4f" % full)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
