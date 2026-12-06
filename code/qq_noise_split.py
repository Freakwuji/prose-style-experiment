"""把"误差"拆成两层：**估计器噪声**（半拆随机性）与**批次间真方差**。

本线一直用 0.011–0.015 的批间 SD 当噪声，但从未把 `half_auc` 自身的随机性分离出来。
若估计器噪声本身就有 0.01，那"批间 SD 0.015"里大部分不是真差异，
而 0.03 的判据下限可能是估计器噪声撑起来的假门槛。

做法：
1. 固定一批，换 12 个 seed（每次 30 reps）⇒ 估计器 SD；
2. 同一批，reps 从 30 提到 200，看 SD 如何缩小 ⇒ 确认是 Monte-Carlo 噪声；
3. 用 4 个 lean6 批的批间 SD 减去估计器方差 ⇒ 真实批次方差与正确 MDE。

零生成成本。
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

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_noise_split.json"
LEAN6 = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"]


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])

    print("=== 1. 估计器噪声：同一批换 12 个 seed（30 reps）===")
    est = {}
    for tag in ("lean6_b3_200", "p91_sc3_200"):
        M = feats_tag(tag)
        vals = [half_auc(H, M, 30, seed=1000 + s) for s in range(12)]
        est[tag] = vals
        print("%-14s 均值 %.4f  SD %.4f  范围 %.4f–%.4f"
              % (tag, np.mean(vals), np.std(vals, ddof=1), min(vals), max(vals)))

    print("\n=== 2. reps 越多越稳（同一批）===")
    M = feats_tag("lean6_b3_200")
    for reps in (30, 60, 120, 240):
        vals = [half_auc(H, M, reps, seed=2000 + s) for s in range(6)]
        print("reps=%-4d 均值 %.4f  SD %.4f" % (reps, np.mean(vals), np.std(vals, ddof=1)))

    print("\n=== 3. 批间 SD 分解（4 个 lean6 批，seed 固定 777）===")
    per = []
    for t in LEAN6:
        v = half_auc(H, feats_tag(t), 240, seed=777)
        per.append(float(v))
        print("  %-14s %.4f" % (t, v))
    sd_batch = float(np.std(per, ddof=1))
    sd_est = float(np.std(est["lean6_b3_200"], ddof=1))
    print("\n批间 SD（含估计器噪声） = %.4f" % sd_batch)
    print("估计器 SD（30 reps）    = %.4f" % sd_est)
    true = max(sd_batch ** 2 - sd_est ** 2, 0.0) ** 0.5
    print("⇒ 真实批次方差 SD       = %.4f" % true)

    print("\n=== 4. 正确 MDE（双侧 α=0.05, power=0.8 ⇒ 2.8·SE）===")
    for k in (1, 2, 3):
        se = (2 * true ** 2 / k) ** 0.5
        print("  %d 批/臂 ⇒ SE %.4f ⇒ MDE ≈ %.4f" % (k, se, 2.8 * se))
    print("\n对照：本线现行判据下限 0.03、AUC 标称精度 ±0.015–0.018")

    OUT.write_text(json.dumps({
        "est_sd_30reps": {k: float(np.std(v, ddof=1)) for k, v in est.items()},
        "lean6_per_batch": per, "sd_batch": sd_batch, "sd_est": sd_est,
        "sd_true": float(true),
        "mde": {str(k): float(2.8 * (2 * true ** 2 / k) ** 0.5) for k in (1, 2, 3)},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
