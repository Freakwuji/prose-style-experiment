"""小批探测：给定 tag，报 n / |d| / AUC / 七轴 z。用于在花 200 份配额前判断方向。"""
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


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    for tag in argv:
        try:
            M = feats_tag(tag)
        except FileNotFoundError:
            print("%-20s 无缓存/无数据" % tag)
            continue
        if len(M) < 5:
            print("%-20s 样本不足 %d" % (tag, len(M)))
            continue
        z = (M.mean(0) - mu) / sd
        auc = half_auc(H, M, 30, seed=13)
        print("%-20s n=%3d |d|=%.3f AUC=%.4f  %s"
              % (tag, len(M), np.linalg.norm(z), auc,
                 " ".join("%s%+.2f" % (a, v) for a, v in zip(AX, z))))
    print("\n参照：deepseek-flash lean6 组 |d|≈1.08 AUC=0.809 ｜ qwen-flash |d|2.32 AUC=0.946")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
