"""**端到端可复现性检验**：从原著（仓库内脚本重切窗口）→ 七轴 → 对 lean6 的 AUC。

问题（`plans/365 §五`）：`qq_human_vs_gen2.json` 没有重建脚本。
若"重切窗口"这条路给出的 AUC 与台账 0.8086 一致，provenance 缺口在实践中就被补上了；
若差得远，说明口径不同（`plans/351` 已知切窗方式能让同一批人类文本从 0.82 漂到 0.97），
那就只能说"结论另有独立复现路径"，不能说"可重建"。

用现成缓存 `results/qq_human_win_feats.json`（`qq_human_band.py` 的 765 字窗口特征）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_feat_cache import feats_tag  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

WIN = ROOT / "results" / "qq_human_win_feats.json"
LEAN6 = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]


def main() -> int:
    d = json.loads(WIN.read_text(encoding="utf-8"))
    byw = {a: np.array(v, float) for a, v in d.items()}
    for a, v in byw.items():
        print("%-4s %4d 窗口  形状 %s" % (a, v.shape[0], v.shape))
    H = np.vstack([v for v in byw.values()])
    print("\n合计 %d 窗口（重切）" % len(H))

    print("\n%-16s %8s %8s" % ("lean6 批", "AUC", "台账"))
    base = {"p64L_200": 0.8161, "p72L_200": 0.8210, "lean6_b2_200": 0.7883, "lean6_b3_200": 0.8096}
    got = []
    for t in LEAN6:
        v = float(half_auc(H, feats_tag(t), 240, seed=777))
        got.append(v)
        print("%-16s %8.4f %8.4f" % (t, v, base[t]))
    print("\n重切均值 %.4f ｜ 台账均值 %.4f ｜ 差 %+.4f"
          % (np.mean(got), np.mean(list(base.values())), np.mean(got) - np.mean(list(base.values()))))
    print("（同一批人类文本、不同切窗 ⇒ 见 plans/351：可差 0.13）")

    # 作者间可分性（该口径下）
    from itertools import combinations
    print("\n该口径下的作者间 AUC：")
    for a, b in combinations(byw, 2):
        print("  %s/%s %.4f" % (a, b, float(half_auc(byw[a], byw[b], 60, seed=71))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
