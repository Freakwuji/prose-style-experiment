"""P56：去掉 Bc/S1 能否压低批间漂移（`plans/309`）。纯本地，无 bootstrap。"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_author_auc import half_auc  # noqa: E402
from qq_feat_cache import feats_tag  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_drop_axis.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
SUBS = {
    "full7": AX,
    "noBc": ["O3c", "O3", "S1", "C2", "C", "ci"],
    "noBcS1": ["O3c", "O3", "C2", "C", "ci"],
    "content4": ["O3c", "O3", "C2", "C"],
}
GROUPS = {
    "8k+long2": ["b_conn_long2", "r8k_long2_200", "r8k_long2_b3_200", "r8k_long2_b4_200"],
    "lean6": ["s1_lean6_200", "lean6_b2_200", "lean6_b3_200"],
}
SPLITS = 100


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    idx = {a: AX.index(a) for a in AX}
    res = {}
    for name, axes in SUBS.items():
        cols = [idx[a] for a in axes]
        Hs = H[:, cols]
        rows = {}
        for g, tags in GROUPS.items():
            v = []
            for t in tags:
                M = feats_tag(t)[:, cols]
                v.append(float(half_auc(M, Hs, SPLITS)))
            rows[g] = {"batches": v, "mean": float(np.mean(v)),
                       "sd": float(np.std(v, ddof=1)) if len(v) > 1 else float("nan")}
        allv = [x for g in rows for x in rows[g]["batches"]]
        res[name] = {"by_recipe": rows, "mean": float(np.mean(allv)),
                     "sd": float(np.std(allv, ddof=1))}
        print("%-9s AUC 均值=%.4f | 批间SD=%.4f | 8k+long2 SD=%.4f lean6 SD=%.4f"
              % (name, res[name]["mean"], res[name]["sd"],
                 rows["8k+long2"]["sd"], rows["lean6"]["sd"]), flush=True)
    base = res["full7"]
    print("\n%-9s %8s %8s %10s" % ("子集", "AUC", "SD比", "ΔAUC"))
    for name in SUBS:
        r = res[name]
        print("%-9s %8.4f %8.3f %+10.4f" % (name, r["mean"], r["sd"] / base["sd"], r["mean"] - base["mean"]))
    ratio = res["noBc"]["sd"] / base["sd"]
    x1 = ratio <= 0.70
    x2 = ratio > 0.90
    x3 = abs(res["noBc"]["mean"] - base["mean"]) <= 0.010
    print("\n判据(plans/309 §三)：X1 Bc是独立抖源=%s（SD比%.3f） | X2 Bc只是尺子细=%s | X3 Bc可安全去掉=%s（ΔAUC%+.4f）"
          % (x1, ratio, x2, x3, res["noBc"]["mean"] - base["mean"]))
    out = {"subsets": res, "sd_ratio_noBc": float(ratio),
           "criteria": {"X1": bool(x1), "X2": bool(x2), "X3": bool(x3)}}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
