"""跨配置检查：**O3c（前 20 句字面重合）与 AUC 的关系**——P92 值不值得花钱的先验。

背景（`results/qq_axis_machine.json`）：机器侧留一轴 +=> **O3c 是判别力最大的单轴**
（去掉它联合 AUC 0.8135 → 0.7458，贡献 −0.068），机器 33.5 vs 人类 46.8（z −0.66）。
但本线五条证据都说"推轴不等于降 AUC"⇒ 先看**跨配置**：O3c 越接近人类，AUC 是否越低？

零生成成本（特征全部走缓存）。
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
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_o3c_x.json"

# 已有批次（配置多样：基线/加键/禁比喻/配额/句长/位置/场景3）
TAGS = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200",
        "p82_calib_200", "p83_nocmp_200", "p84_quota_200", "p84b_only3q_200",
        "p86_only3_a_200", "p87b_only3_200", "p88_slen_200", "p89_tail_200",
        "p90_pos_200", "p91_sc3_200"]


def spearman(x: list[float], y: list[float]) -> float:
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    rx -= rx.mean()
    ry -= ry.mean()
    return float((rx @ ry) / np.sqrt((rx @ rx) * (ry @ ry)))


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    hu = H.mean(0)

    rows = []
    for t in TAGS:
        if not (POOL / t).exists():
            print("跳过（无此批）：%s" % t)
            continue
        n = len(list((POOL / t).glob("*.md")))
        M = feats_tag(t)
        auc = half_auc(H, M, 30, seed=97)
        rows.append((t, n, M[:, 0].mean(), float(auc)))
    print("%-18s %5s %9s %9s" % ("批", "n", "O3c", "AUC"))
    for t, n, o3c, auc in rows:
        print("%-18s %5d %9.2f %9.4f" % (t, n, o3c, auc))
    print("\n人类 O3c = %.2f" % hu[0])

    o = [r[2] for r in rows]
    a = [r[3] for r in rows]
    print("\nSpearman(O3c, AUC) = %+.3f   （n=%d 批）" % (spearman(o, a), len(rows)))
    dev = [abs(x - hu[0]) for x in o]
    print("Spearman(|O3c−人类|, AUC) = %+.3f" % spearman(dev, a))
    near = [(t, x, y) for t, _, x, y in rows if abs(x - hu[0]) < 8]
    far = [(t, x, y) for t, _, x, y in rows if abs(x - hu[0]) >= 8]
    if near:
        print("O3c 接近人类（±8 内）%d 批：AUC 均值 %.4f" % (len(near), np.mean([y for _, _, y in near])))
    if far:
        print("O3c 远离人类（±8 外）%d 批：AUC 均值 %.4f" % (len(far), np.mean([y for _, _, y in far])))
    OUT.write_text(json.dumps([{"tag": t, "n": n, "o3c": x, "auc": y} for t, n, x, y in rows],
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
