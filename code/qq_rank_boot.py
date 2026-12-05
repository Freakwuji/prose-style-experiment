"""P52：带真实区间的配方排名表（`plans/304`）。纯本地。"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_rank_boot.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
ARMS = ["s1_base_n140", "s1_nobare_200", "s1_nob_nb2_200", "seam2_1",
        "s1_lean6_200", "s1_lean6_long2_200", "s1_lean6_h2_200", "s1_h2_8key_200",
        "b_conn_long2", "r8k_long2_200", "r8k_nd_long2_200"]
BASE = "s1_lean6_200"
REPS = 50
SPLITS = 100
N_M = 200
SEED = 52


def feats(tag: str) -> np.ndarray:
    fs = sorted((POOL / tag).glob("*.md"))
    return np.array([[float(B.feat(p.read_text(encoding="utf-8-sig"))[k]) for k in AX] for p in fs], float)


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    works = [np.array(v, float) for v in byw.values()]
    nw = len(works)
    mats = {}
    for a in ARMS:
        mats[a] = feats(a)
        print("%-24s %d 篇" % (a, len(mats[a])), flush=True)
    rng = np.random.default_rng(SEED)
    aucs = {a: [] for a in ARMS}
    Hs = []
    for k in range(REPS):
        idx = rng.integers(0, nw, nw)
        H = np.vstack([works[i] for i in idx])
        Hs.append(len(H))
        for a in ARMS:
            M = mats[a]
            Mb = M[rng.integers(0, len(M), N_M)]
            aucs[a].append(float(half_auc(Mb, H, SPLITS)))
        if (k + 1) % 10 == 0:
            print("  %d/%d" % (k + 1, REPS), flush=True)
    res = {a: {"mean": float(np.mean(v)), "sd": float(np.std(v, ddof=1)),
               "ci": [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]} for a, v in aucs.items()}
    order = sorted(ARMS, key=lambda a: res[a]["mean"])
    print("\n%-24s %7s %7s  %-18s %s" % ("臂", "AUC", "SD", "95%区间", "vs lean6 Δ(95%)"))
    base_v = np.array(aucs[BASE])
    summary = {}
    for a in order:
        v = np.array(aucs[a])
        dv = v - base_v
        lo, hi = np.percentile(dv, 2.5), np.percentile(dv, 97.5)
        tag = "优于" if hi < 0 else ("劣于" if lo > 0 else "不可判")
        print("%-24s %7.4f %7.4f  [%.4f,%.4f]  %+.4f [%+.4f,%+.4f] %s"
              % (a, res[a]["mean"], res[a]["sd"], res[a]["ci"][0], res[a]["ci"][1],
                 dv.mean(), lo, hi, tag), flush=True)
        summary[a] = {"auc": res[a]["mean"], "sd": res[a]["sd"], "ci": res[a]["ci"],
                      "d_mean": float(dv.mean()), "d_ci": [float(lo), float(hi)], "verdict": tag}
    med_rank = {}
    for a in ARMS:
        ranks = []
        arr = {b: np.array(aucs[b]) for b in ARMS}
        for k in range(REPS):
            r = sorted(ARMS, key=lambda b: arr[b][k])
            ranks.append(r.index(a) + 1)
        med_rank[a] = float(np.median(ranks))
    print("\n%-24s %8s %8s" % ("臂", "点估计名次", "bootstrap中位名次"))
    point_rank = {a: i + 1 for i, a in enumerate(order)}
    k3 = False
    for a in order:
        d1, d2 = point_rank[a], med_rank[a]
        if abs(d1 - d2) >= 3:
            k3 = True
        print("%-24s %8d %8.1f  %s" % (a, d1, d2, "⚠️" if abs(d1 - d2) >= 3 else ""))
    k1 = any(s["verdict"] == "优于" for a, s in summary.items() if a != BASE)
    k2 = not k1
    print("\n判据(plans/304 §三)：K1 有臂可判优于 lean6=%s | K2 无臂可判=%s | K3 排名不稳=%s" % (k1, k2, k3))
    out = {"arms": summary, "point_rank": point_rank, "median_rank": med_rank,
           "criteria_detail_note": "med_rank 为 bootstrap 名次的中位数",
           "criteria": {"K1": bool(k1), "K2": bool(k2), "K3": bool(k3)},
           "reps": REPS, "n_machine": N_M}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
