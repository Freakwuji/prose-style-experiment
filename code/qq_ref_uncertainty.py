"""P43：|d| 对人类参照池实现的抽样不确定性（探索性→已标明，`plans/295`）。纯本地，即时。"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_ref_uncertainty.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]


def numkey(p: Path) -> int:
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    fs = sorted((POOL / "s1_lean6_200").glob("*.md"), key=numkey)
    M = np.array([[float(B.feat(p.read_text(encoding="utf-8-sig"))[k]) for k in AX] for p in fs], float)
    print("人类 %d 块 / 机器 %d 篇" % (len(H), len(M)))

    full_mu, full_sd = H.mean(0), H.std(0, ddof=1)
    z_full = (M.mean(0) - full_mu) / full_sd
    print("全量参照：|d| = %.3f  AUC = %.3f" % (np.linalg.norm(z_full), half_auc(M, H, 200)))

    out = {"n_human": len(H), "n_machine": len(M),
           "full": {"l2": float(np.linalg.norm(z_full)), "auc": float(half_auc(M, H, 200))},
           "subsamples": {}}
    for n in (200, 400, 1000):
        rng = np.random.default_rng(43 + n)
        l2s, aucs = [], []
        for _ in range(200):
            idx = rng.choice(len(H), n, replace=False)
            Hs = H[idx]
            mu, sd = Hs.mean(0), Hs.std(0, ddof=1)
            z = (M.mean(0) - mu) / sd
            l2s.append(float(np.linalg.norm(z)))
            if len(aucs) < 40:
                aucs.append(float(half_auc(M, Hs, 100)))
        l2s = np.array(l2s)
        print("\n人类子样本 n=%d（200 次重抽）：|d| 均值 %.3f  SD %.3f  [%.3f, %.3f]"
              % (n, l2s.mean(), l2s.std(ddof=1), np.percentile(l2s, 2.5), np.percentile(l2s, 97.5)))
        if aucs:
            a = np.array(aucs)
            print("   AUC 均值 %.3f  SD %.3f  [%.3f, %.3f]" % (a.mean(), a.std(ddof=1),
                                                             np.percentile(a, 2.5), np.percentile(a, 97.5)))
        out["subsamples"][str(n)] = {"l2_mean": float(l2s.mean()), "l2_sd": float(l2s.std(ddof=1)),
                                     "l2_ci": [float(np.percentile(l2s, 2.5)), float(np.percentile(l2s, 97.5))],
                                     "auc_mean": float(np.mean(aucs)) if aucs else None,
                                     "auc_sd": float(np.std(aucs, ddof=1)) if aucs else None}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
