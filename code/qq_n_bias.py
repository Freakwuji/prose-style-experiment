"""P50：|d| 与 AUC 对池子大小的依赖（`plans/302`）。纯本地。"""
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
OUT = ROOT / "results" / "qq_n_bias.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
BATCHES = ["b_conn_long2", "b_long2_s2", "r8k_long2_200"]
S1_ONLY = ["b_conn_long2", "r8k_long2_200"]
NS = [50, 100, 150, 200, 300, 400, 600]
REPS = 20
SEED = 50


def feats(tag: str) -> np.ndarray:
    fs = sorted((POOL / tag).glob("*.md"))
    return np.array([[float(B.feat(p.read_text(encoding="utf-8-sig"))[k]) for k in AX] for p in fs], float)


def curve(P, H, mu, sd, rng, label):
    print("\n=== %s（池 %d 篇）===" % (label, len(P)))
    print("%6s %8s %8s %8s %8s %8s" % ("n", "|d|均值", "|d|SD", "AUC均值", "AUC SD", "z_O3c均值"))
    rows = {}
    for n in NS:
        if n > len(P):
            continue
        l2s, aucs = [], []
        for _ in range(REPS):
            idx = rng.choice(len(P), n, replace=False)
            M = P[idx]
            z = (M.mean(0) - mu) / sd
            l2s.append(float(np.linalg.norm(z)))
            aucs.append(float(half_auc(M, H, 100)))
        rows[str(n)] = {"l2_mean": float(np.mean(l2s)), "l2_sd": float(np.std(l2s, ddof=1)),
                        "auc_mean": float(np.mean(aucs)), "auc_sd": float(np.std(aucs, ddof=1))}
        print("%6d %8.3f %8.3f %8.4f %8.4f" % (n, np.mean(l2s), np.std(l2s, ddof=1), np.mean(aucs), np.std(aucs, ddof=1)))
    return rows


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    rng = np.random.default_rng(SEED)
    P = np.vstack([feats(t) for t in BATCHES])
    P1 = np.vstack([feats(t) for t in S1_ONLY])
    L = feats("s1_lean6_200")
    out = {"ns": NS, "reps": REPS}
    out["long2_mixed"] = curve(P, H, mu, sd, rng, "8键+long2 三批合并（场景1+场景2）")
    out["long2_s1"] = curve(P1, H, mu, sd, rng, "8键+long2 只场景1（两批）")
    out["lean6"] = curve(L, H, mu, sd, rng, "lean6（单批 200）")

    def drop(rows):
        ks = [k for k in ("50", "600") if k in rows]
        if len(ks) < 2:
            ks = [k for k in ("100", "400") if k in rows]
        return rows[ks[-1]]["l2_mean"] - rows[ks[0]]["l2_mean"]

    dl = drop(out["long2_mixed"])
    print("\n判据(plans/302 §三)：从 n=50 到 n=600 的 |d| 变化 = %+.3f" % dl)
    n1 = dl <= -0.15
    n2 = abs(dl) < 0.05
    print("  N1 强 n 依赖(%+.3f<=-0.15)=%s | N2 弱(|%.3f|<0.05)=%s | 灰区=%s"
          % (dl, n1, dl, n2, not n1 and not n2))
    # 同 n=200 下的三批 vs lean6 对照
    print("\n同 n=200 对照（各 20 次子集均值）：")
    for k in ("long2_mixed", "long2_s1", "lean6"):
        r = out[k]["200"]
        print("  %-14s |d|=%.3f  AUC=%.4f" % (k, r["l2_mean"], r["auc_mean"]))
    out["criteria"] = {"N1": bool(n1), "N2": bool(n2), "drop_50_600": float(dl)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
