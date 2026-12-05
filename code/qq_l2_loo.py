"""P66：`|d|` 的**留一轴（LOO）稳健性**——`long2` 包的优势是否依赖单一 `ci` 轴（`plans/321`）。纯本地。"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_feat_cache import feats_tag  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_l2_loo.json"
AXES = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
ARMS = {"lean6": "p62L_200", "9key": "p62K_200"}
REPS = 40
N_M = 200
SEED = 66


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    works = [np.array(v, float) for v in byw.values()]
    nw = len(works)
    mats = {k: feats_tag(t) for k, t in ARMS.items()}
    keep_sets = [("全部七轴", list(range(7)))]
    for i, a in enumerate(AXES):
        keep_sets.append(("去掉 %s" % a, [j for j in range(7) if j != i]))
    rng = np.random.default_rng(SEED)
    draws = []
    for _ in range(REPS):
        H = np.vstack([works[i] for i in rng.integers(0, nw, nw)])
        idx = {k: rng.integers(0, len(M), N_M) for k, M in mats.items()}
        draws.append((H, idx))
    res = {"deltas": {}}
    print("%-12s %8s %8s %9s %20s" % ("轴集", "|d| lean6", "|d| 9键", "Δ", "95% 区间"))
    for label, keep in keep_sets:
        vals = {k: [] for k in mats}
        for H, idx in draws:
            Hs = H[:, keep]
            mu, sd = Hs.mean(0), Hs.std(0, ddof=1)
            for k, M in mats.items():
                Mb = M[idx[k]][:, keep]
                vals[k].append(float(np.linalg.norm((Mb.mean(0) - mu) / sd)))
        a = np.array(vals["lean6"])
        b = np.array(vals["9key"])
        dv = b - a
        lo, hi = np.percentile(dv, [2.5, 97.5])
        res["deltas"][label] = {"lean6": float(a.mean()), "9key": float(b.mean()),
                                "delta": float(dv.mean()), "ci": [float(lo), float(hi)]}
        print("%-12s %8.3f %8.3f %+9.3f   [%+.3f,%+.3f]" % (label, a.mean(), b.mean(), dv.mean(), lo, hi))
    base = res["deltas"]["全部七轴"]["delta"]
    ci_only = res["deltas"]["去掉 ci"]["delta"]
    print("\n判据(plans/321 §三)：F1 成立 = 去掉 ci 后 |Δ| 缩到 < 一半（≥ −0.13 视为缩水）")
    print("  全部七轴 Δ=%+.3f → 去掉 ci Δ=%+.3f（缩水 %.0f%%）"
          % (base, ci_only, 100 * (1 - abs(ci_only) / abs(base)) if base else 0))
    f1 = abs(ci_only) < 0.5 * abs(base)
    print("  F1 成立=%s" % f1)
    res["criteria"] = {"F1": bool(f1),
                       "shrink": float(1 - abs(ci_only) / abs(base)) if base else None}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
