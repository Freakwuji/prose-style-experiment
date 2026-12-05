"""P57：conn 变体的 S1 合规性 / |d| / AUC（`plans/310`）。纯本地。"""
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
OUT = ROOT / "results" / "qq_conn_compliant.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
ARMS = {"cn2_200": "conn2 空fill", "cn1_200": "conn1 空fill",
        "s1_base_n140": "state 空fill（参照）", "c_base_150": "conn 空fill（违规参照）"}
REPS = 50
SPLITS = 100
N_M = 200
SEED = 57


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    works = [np.array(v, float) for v in byw.values()]
    nw = len(works)
    H_all = np.vstack(works)
    mu, sd = H_all.mean(0), H_all.std(0, ddof=1)
    i_s1 = AX.index("S1")
    mats = {}
    for t in ARMS:
        try:
            mats[t] = feats_tag(t)
        except FileNotFoundError:
            print("⚠ 缺 %s" % t)
    rng = np.random.default_rng(SEED)
    draws = [np.vstack([works[i] for i in rng.integers(0, nw, nw)]) for _ in range(REPS)]
    res = {}
    for t, M in mats.items():
        z = (M.mean(0) - mu) / sd
        vals = [float(half_auc(M[rng.integers(0, len(M), N_M)], H, SPLITS)) for H in draws]
        res[t] = {"n": len(M), "l2": float(np.linalg.norm(z)),
                  "z": {a: float(v) for a, v in zip(AX, z)},
                  "auc": float(np.mean(vals)),
                  "ci": [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]}
        print("%-14s n=%3d |d|=%.3f  S1_z=%+6.2f  AUC=%.4f [%.4f,%.4f]"
              % (t, res[t]["n"], res[t]["l2"], res[t]["z"]["S1"], res[t]["auc"], *res[t]["ci"]), flush=True)
    ok = [t for t in ("cn2_200", "cn1_200") if t in res]
    c1 = all(res[t]["z"]["S1"] <= 1.5 for t in ok) if ok else False
    c2 = all(res[t]["l2"] < 1.80 for t in ok) if ok else False
    c3 = all(res[t]["auc"] <= 0.898 for t in ok) if ok else False
    if "s1_base_n140" in res:
        for t in ok:
            print("  %s vs state: Δ|d|=%+.3f  ΔS1_z=%+.2f  ΔAUC=%+.4f"
                  % (t, res[t]["l2"] - res["s1_base_n140"]["l2"],
                     res[t]["z"]["S1"] - res["s1_base_n140"]["z"]["S1"],
                     res[t]["auc"] - res["s1_base_n140"]["auc"]))
    print("\n判据(plans/310 §四)：C1 S1合规(z≤+1.5)=%s | C2 |d|<1.80=%s | C3 AUC≤0.898=%s（C3 单批仅作待复现）"
          % (c1, c2, c3))
    out = {"arms": res, "criteria": {"C1": bool(c1), "C2": bool(c2), "C3_single_batch": bool(c3)}}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
