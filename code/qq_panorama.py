"""**全批次全景表 + Pareto 前沿**：本线试过的每个配置，最终落在哪。

问题：`lean6` 是"最好的一个"，这句话有数据支持吗？
做法：把所有 n≥150 的批次统一算一遍 AUC（240 reps，seed 777）与 `|d|`，
按 AUC 排序，并标出**有没有任何配置同时优于 lean6**（AUC 更低且 `|d|` 更小）。

零生成成本（特征走缓存）。
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_feat_cache import feats_tag  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_panorama.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw: dict[str, list] = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)

    rows = []
    for p in sorted(POOL.iterdir()):
        if not p.is_dir():
            continue
        n = len(list(p.glob("*.md")))
        if n < 150:
            continue
        try:
            M = feats_tag(p.name)
        except Exception as e:  # noqa: BLE001
            print("跳过 %s（%s）" % (p.name, e))
            continue
        rows.append((p.name, n, float(np.linalg.norm((M.mean(0) - mu) / sd)),
                     float(half_auc(H, M, 240, seed=777))))
    rows.sort(key=lambda r: r[3])
    print("%-22s %4s %8s %8s" % ("批", "n", "|d|", "AUC"))
    for t, n, l2, auc in rows:
        print("%-22s %4d %8.3f %8.4f" % (t, n, l2, auc))

    base = [r for r in rows if "lean6" in r[0] or r[0] in ("p64L_200", "p72L_200")]
    if base:
        b_auc = float(np.mean([r[3] for r in base]))
        b_l2 = float(np.mean([r[2] for r in base]))
        print("\nlean6 参照：AUC 均值 %.4f（%d 批）｜|d| 均值 %.3f" % (b_auc, len(base), b_l2))
        dom = [r for r in rows if r[3] < b_auc and r[2] < b_l2]
        print("同时优于 lean6（AUC 更低且 |d| 更小）的配置：%s"
              % ("、".join(r[0] for r in dom) if dom else "**一个都没有**"))
        near = [r for r in rows if r[3] < b_auc - 0.02]
        print("AUC 至少低 0.02 的配置：%s" % ("、".join(r[0] for r in near) if near else "无"))

    OUT.write_text(json.dumps([{"tag": t, "n": n, "l2": l2, "auc": a} for t, n, l2, a in rows],
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
