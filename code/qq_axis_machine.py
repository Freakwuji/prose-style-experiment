"""机器侧轴诊断：人机可分性由哪些轴承担？（单轴 AUC + 留一轴联合 AUC）

机器侧只做过 `|d|`（L2 距离），没做**每轴单独的判别力**。这决定了"若还有杠杆，只能在哪个轴上"。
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

AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REF = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_axis_machine.json"


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    M = np.vstack([feats_tag(t) for t in REF])
    hu, mu = H.mean(0), H.std(0, ddof=1)

    print("=== 1. 单轴判别力（1 维 half_auc，人 vs 机器）===")
    print("%-5s %10s %10s %8s %10s" % ("轴", "人类均值", "机器均值", "z", "单轴AUC"))
    uni = {}
    for i, a in enumerate(AX):
        auc = half_auc(H[:, [i]], M[:, [i]], 30, seed=91)
        z = (M[:, i].mean() - hu[i]) / mu[i]
        uni[a] = float(auc)
        print("%-5s %10.2f %10.2f %+8.2f %10.4f" % (a, hu[i], M[:, i].mean(), z, auc))

    print("\n=== 2. 联合 AUC 的留一轴贡献 ===")
    full = half_auc(H, M, 30, seed=91)
    print("全 7 轴联合 AUC = %.4f" % full)
    print("%-12s %10s %10s" % ("去掉", "联合AUC", "贡献"))
    drop = {}
    for i, a in enumerate(AX):
        idx = [j for j in range(len(AX)) if j != i]
        v = half_auc(H[:, idx], M[:, idx], 30, seed=91)
        drop[a] = float(v)
        print("%-12s %10.4f %+10.4f" % ("去掉 " + a, v, v - full))

    order = sorted(AX, key=lambda a: drop[a] - full)
    print("\n按「去掉后 AUC 降得最多」排序（= 该轴承担的判别力最大）：%s" % " > ".join(order))
    OUT.write_text(json.dumps({"univariate": uni, "joint": float(full),
                               "drop_one": drop,
                               "order": order}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
