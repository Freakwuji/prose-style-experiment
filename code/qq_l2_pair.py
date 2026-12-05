"""P60：同期配对的两臂 `|d|` 差（`plans/315`）。纯本地，配对双层 bootstrap。"""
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
OUT = ROOT / "results" / "qq_l2_pair.json"
ARMS = {"lean6": "p62L_200", "long2": "p62K_200"}
REPS = 60
N_M = 200
SEED = 60


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    works = [np.array(v, float) for v in byw.values()]
    nw = len(works)
    mats = {}
    for name, tag in ARMS.items():
        try:
            mats[name] = feats_tag(tag)
        except FileNotFoundError:
            print("⚠ 缺 %s（%s）" % (name, tag))
    if len(mats) < 2:
        return 1
    rng = np.random.default_rng(SEED)
    vals = {k: [] for k in mats}
    for _ in range(REPS):
        H = np.vstack([works[i] for i in rng.integers(0, nw, nw)])
        mu, sd = H.mean(0), H.std(0, ddof=1)
        for name, M in mats.items():
            Mb = M[rng.integers(0, len(M), N_M)]
            vals[name].append(float(np.linalg.norm((Mb.mean(0) - mu) / sd)))
    res = {}
    for name, v in vals.items():
        a = np.array(v)
        res[name] = {"mean": float(a.mean()), "sd": float(a.std(ddof=1)),
                     "ci": [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]}
        print("%-6s |d|=%.3f SD=%.4f 95%%[%.3f,%.3f]" % (name, a.mean(), a.std(ddof=1),
                                                         *np.percentile(a, [2.5, 97.5])))
    dv = np.array(vals["long2"]) - np.array(vals["lean6"])
    lo, hi = np.percentile(dv, [2.5, 97.5])
    print("Δ|d|(long2−lean6) = %+.3f SD=%.4f 95%%[%+.3f,%+.3f] P(Δ<0)=%.2f"
          % (dv.mean(), dv.std(ddof=1), lo, hi, float((dv < 0).mean())))
    sd_single = max(res[k]["sd"] for k in res)
    n1 = hi < 0
    n2 = lo <= 0 <= hi
    n3 = abs(float(dv.mean())) < 0.13
    n4 = sd_single <= 0.08
    print("\n判据(plans/315 §三)：N1 可判优于=%s | N2 仍不可判=%s | N3 效应<MDE=%s（|Δ|=%.3f） | N4 同期SD≤0.08=%s（%.4f）"
          % (n1, n2, n3, abs(float(dv.mean())), n4, sd_single))
    res["_delta"] = {"mean": float(dv.mean()), "sd": float(dv.std(ddof=1)),
                     "ci": [float(lo), float(hi)], "p_neg": float((dv < 0).mean())}
    res["criteria"] = {"N1": bool(n1), "N2": bool(n2), "N3": bool(n3), "N4": bool(n4)}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
