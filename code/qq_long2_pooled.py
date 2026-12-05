"""P49：同配方三批合并估计（`plans/301`）。纯本地。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_long2_pooled.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
BATCHES = ["b_conn_long2", "b_long2_s2", "r8k_long2_200"]
LEAN = ["s1_lean6_200"]
REPEAT = 20


def feats(tag: str) -> np.ndarray:
    fs = sorted((POOL / tag).glob("*.md"))
    return np.array([[float(B.feat(p.read_text(encoding="utf-8-sig"))[k]) for k in AX] for p in fs], float)


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    out = {"batches": {}, "pooled": {}, "lean": {}}
    print("%-22s %5s %7s %7s   %7s %7s" % ("批", "n", "|d|", "AUC", "AUC均值", "AUC SD"))
    mats = []
    for tag in BATCHES:
        M = feats(tag)
        mats.append(M)
        z = (M.mean(0) - mu) / sd
        aucs = [half_auc(M, H, 200) for _ in range(REPEAT)]
        out["batches"][tag] = {"n": len(M), "l2": float(np.linalg.norm(z)),
                               "auc": float(np.mean(aucs)), "auc_sd": float(np.std(aucs, ddof=1))}
        print("%-22s %5d %7.3f %7.3f   %7.4f %7.4f" % (tag, len(M), np.linalg.norm(z),
                                                        np.mean(aucs), np.mean(aucs), np.std(aucs, ddof=1)))
    P = np.vstack(mats)
    z = (P.mean(0) - mu) / sd
    aucs = [half_auc(P, H, 200) for _ in range(REPEAT)]
    lo, hi = np.percentile(aucs, 2.5), np.percentile(aucs, 97.5)
    print("%-22s %5d %7.3f %7.3f   %7.4f %7.4f  CI[%.4f, %.4f]"
          % ("合并(3批)", len(P), np.linalg.norm(z), np.mean(aucs), np.mean(aucs),
             np.std(aucs, ddof=1), lo, hi))
    out["pooled"] = {"n": len(P), "l2": float(np.linalg.norm(z)), "auc": float(np.mean(aucs)),
                     "auc_sd": float(np.std(aucs, ddof=1)), "ci": [float(lo), float(hi)]}
    for tag in LEAN:
        M = feats(tag)
        a = [half_auc(M, H, 200) for _ in range(REPEAT)]
        zz = (M.mean(0) - mu) / sd
        print("%-22s %5d %7.3f %7.3f   %7.4f %7.4f" % (tag, len(M), np.linalg.norm(zz),
                                                        np.mean(a), np.mean(a), np.std(a, ddof=1)))
        out["lean"][tag] = {"n": len(M), "l2": float(np.linalg.norm(zz)),
                            "auc": float(np.mean(a)), "auc_sd": float(np.std(a, ddof=1))}
    single = [v["auc"] for v in out["batches"].values()]
    spread = max(single) - min(single)
    lean_auc = out["lean"]["s1_lean6_200"]["auc"]
    q1 = hi < lean_auc
    q2 = lo <= lean_auc <= hi
    q3 = spread > 0.08
    print("\n单批 AUC 极差 = %.3f | lean6 = %.4f | 合并 CI 上界 %.4f" % (spread, lean_auc, hi))
    print("判据(plans/301 §三)：Q1 明确优于=%s | Q2 不可判=%s | Q3 内部异质=%s" % (q1, q2, q3))
    out["criteria"] = {"Q1": bool(q1), "Q2": bool(q2), "Q3": bool(q3),
                       "spread": float(spread), "lean_auc": float(lean_auc)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
