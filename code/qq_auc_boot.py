"""P51：AUC 的真实误差棒（双层 bootstrap，`plans/303`）。纯本地。"""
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
OUT = ROOT / "results" / "qq_auc_boot.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REPS = 60
SPLITS = 100
SEED = 51
LONG2 = ["b_conn_long2", "r8k_long2_200"]          # 只场景 1
LEAN = ["s1_lean6_200"]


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
    print("人类作品 %d 部；机器池：lean6=%s long2=%s" % (nw, LEAN, LONG2))
    MLEAN = np.vstack([feats(t) for t in LEAN])
    ML2 = np.vstack([feats(t) for t in LONG2])
    print("lean6 %d 篇 | long2(场景1) %d 篇" % (len(MLEAN), len(ML2)))

    rng = np.random.default_rng(SEED)
    rows = {"lean": [], "l2": [], "l2_single": []}
    for k in range(REPS):
        idx = rng.integers(0, nw, nw)
        H = np.vstack([works[i] for i in idx])
        Ml = MLEAN[rng.integers(0, len(MLEAN), len(MLEAN))]
        M2 = ML2[rng.integers(0, len(ML2), len(MLEAN))]
        a_l = half_auc(Ml, H, SPLITS)
        a_2 = half_auc(M2, H, SPLITS)
        # 单批（第一份 long2 批）同 n
        single = ML2[: len(MLEAN)][rng.integers(0, len(MLEAN), len(MLEAN))]
        a_s = half_auc(single, H, SPLITS)
        rows["lean"].append(a_l)
        rows["l2"].append(a_2)
        rows["l2_single"].append(a_s)
        if (k + 1) % 10 == 0:
            print("  %d/%d  lean=%.4f l2=%.4f" % (k + 1, REPS, a_l, a_2), flush=True)

    res = {}
    for key, v in rows.items():
        v = np.array(v, float)
        res[key] = {"mean": float(v.mean()), "sd": float(v.std(ddof=1)),
                    "ci": [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]}
        print("%-10s 均值 %.4f  SD %.4f  95%%[%.4f, %.4f]"
              % (key, v.mean(), v.std(ddof=1), np.percentile(v, 2.5), np.percentile(v, 97.5)))
    for key in ("l2", "l2_single"):
        dv = np.array(rows[key]) - np.array(rows["lean"])
        res["d_" + key] = {"mean": float(dv.mean()), "sd": float(dv.std(ddof=1)),
                           "ci": [float(np.percentile(dv, 2.5)), float(np.percentile(dv, 97.5))],
                           "frac_neg": float((dv < 0).mean())}
        print("Δ %-9s 均值 %.4f  SD %.4f  95%%[%.4f, %.4f]  P(Δ<0)=%.2f"
              % (key, dv.mean(), dv.std(ddof=1), np.percentile(dv, 2.5), np.percentile(dv, 97.5),
                 (dv < 0).mean()))
    e1 = res["lean"]["sd"] < 0.02
    ci = res["d_l2"]["ci"]
    e2 = ci[1] < 0
    e3 = ci[0] <= 0 <= ci[1]
    print("\n判据(plans/303 §三)：E1 精度SD<0.02=%s（%.4f） | E2 Δ区间不含0=%s | E3 Δ含0=%s"
          % (e1, res["lean"]["sd"], e2, e3))
    res["criteria"] = {"E1": bool(e1), "E2": bool(e2), "E3": bool(e3)}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
