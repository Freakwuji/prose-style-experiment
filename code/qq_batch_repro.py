"""P53：同配置多批复现（`plans/305`）。纯本地，带特征缓存。"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

sys.path.insert(0, str(ROOT / "code"))
from qq_author_auc import half_auc  # noqa: E402
from qq_feat_cache import feats_tag  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_batch_repro.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
LONG2 = ["r8k_long2_b3_200", "r8k_long2_b4_200", "r8k_long2_200", "b_conn_long2"]
LEAN = ["lean6_b2_200", "lean6_b3_200", "s1_lean6_200"]
REPS = 50
SPLITS = 100
N_M = 200
SEED = 53


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    works = [np.array(v, float) for v in byw.values()]
    nw = len(works)
    H_all = np.vstack(works)
    mu, sd = H_all.mean(0), H_all.std(0, ddof=1)

    mats = {}
    for tag in LONG2 + LEAN:
        try:
            mats[tag] = feats_tag(tag)
            print("%-22s %d 篇" % (tag, len(mats[tag])), flush=True)
        except FileNotFoundError:
            print("%-22s 缺失" % tag)
    rng = np.random.default_rng(SEED)
    draws = [(np.vstack([works[i] for i in rng.integers(0, nw, nw)])) for _ in range(REPS)]

    res = {}
    for tag, M in mats.items():
        idxs = [rng.integers(0, len(M), N_M) for _ in range(REPS)]
        vals = [float(half_auc(M[ix], H, SPLITS)) for ix, H in zip(idxs, draws)]
        z = (M.mean(0) - mu) / sd
        res[tag] = {"n": len(M), "l2": float(np.linalg.norm(z)), "auc": float(np.mean(vals)),
                    "auc_sd": float(np.std(vals, ddof=1)),
                    "ci": [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]}
        print("%-22s |d|=%.3f  AUC=%.4f  [%.4f,%.4f]" % (tag, res[tag]["l2"], res[tag]["auc"],
                                                          *res[tag]["ci"]), flush=True)

    # 新 3 批 lean6 合并池（参照）
    lean_new = [t for t in LEAN if t in mats and t != "s1_lean6_200"]
    if not lean_new:
        lean_new = [t for t in LEAN if t in mats]
    LP = np.vstack([mats[t] for t in lean_new])
    print("\n参照 lean6 合并池：%s（%d 篇）" % (lean_new, len(LP)))
    lean_ref = []
    for H in draws:
        lean_ref.append(float(half_auc(LP[rng.integers(0, len(LP), N_M)], H, SPLITS)))
    lean_ref = np.array(lean_ref)
    print("  lean6 合并池 AUC=%.4f [%.4f,%.4f]" % (lean_ref.mean(), *np.percentile(lean_ref, [2.5, 97.5])))
    res["_lean_ref"] = {"tags": lean_new, "n": len(LP), "auc": float(lean_ref.mean()),
                        "auc_sd": float(lean_ref.std(ddof=1)),
                        "ci": [float(np.percentile(lean_ref, 2.5)), float(np.percentile(lean_ref, 97.5))]}

    print("\n各 long2 批 vs lean6 合并池（配对，共用人类重抽）")
    verdicts = {}
    for tag in [t for t in LONG2 if t in mats]:
        M = mats[tag]
        dv = []
        for H in draws:
            dv.append(float(half_auc(M[rng.integers(0, len(M), N_M)], H, SPLITS)))
        dv = np.array(dv) - lean_ref
        lo, hi = np.percentile(dv, [2.5, 97.5])
        verdicts[tag] = {"d_mean": float(dv.mean()), "d_ci": [float(lo), float(hi)],
                         "better": bool(hi < 0)}
        print("  %-22s Δ=%+.4f [%+.4f,%+.4f] %s" % (tag, dv.mean(), lo, hi,
                                                    "优于" if hi < 0 else ("劣于" if lo > 0 else "不可判")))
    new_batches = [t for t in ("r8k_long2_b3_200", "r8k_long2_b4_200") if t in mats]
    n_better = sum(1 for t in new_batches if verdicts[t]["better"])
    all_better = sum(1 for t in verdicts if verdicts[t]["better"])

    def bsd(tags):
        v = [res[t]["auc"] for t in tags if t in res]
        return float(np.std(v, ddof=1)) if len(v) > 1 else float("nan"), v

    sd_l, vl = bsd([t for t in LONG2 if t in res])
    sd_n, vn = bsd([t for t in LEAN if t in res])
    print("\n批间：long2 各批 AUC = %s  SD=%.4f" % ([round(x, 4) for x in vl], sd_l))
    print("      lean6 各批 AUC = %s  SD=%.4f" % ([round(x, 4) for x in vn], sd_n))
    b3 = max(sd_l, sd_n) >= 0.02
    b1 = n_better >= 2
    b2 = n_better <= 1
    print("\n判据(plans/305 §三)：B0 四批齐全=%s | B1 新批≥2可判优于=%s（%d/%d） | B2 维持不可判=%s | B3 批间SD≥0.02=%s"
          % (len(new_batches) == 2, b1, n_better, len(new_batches), b2, b3))
    res["_verdicts"] = verdicts
    res["_batch_sd"] = {"long2": sd_l, "lean6": sd_n}
    res["criteria"] = {"B0": len(new_batches) == 2, "B1": bool(b1), "B2": bool(b2),
                       "B3": bool(b3), "n_better_new": int(n_better), "n_better_all": int(all_better)}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
