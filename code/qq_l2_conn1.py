"""P68：`conn1` vs `state` 的同期配对（`plans/322`，重做清单 R2）。"""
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
OUT = ROOT / "results" / "qq_l2_conn1.json"
ARMS = {"state": "p68_state_200", "conn1": "p68_conn1_200"}
REPS = 60
N_M = 200
SEED = 68


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    works = [np.array(v, float) for v in byw.values()]
    nw = len(works)
    H0 = np.array([x for v in byw.values() for x in v], float)
    mu0, sd0 = H0.mean(0), H0.std(0, ddof=1)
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
        z = (mats[name].mean(0) - mu0) / sd0
        res[name] = {"mean": float(a.mean()), "sd": float(a.std(ddof=1)),
                     "ci": [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))],
                     "z": [round(float(x), 4) for x in z]}
        print("%-6s |d|=%.3f SD=%.4f 95%%[%.3f,%.3f]  z: %s"
              % (name, a.mean(), a.std(ddof=1), *np.percentile(a, [2.5, 97.5]),
                 " ".join("%+.2f" % x for x in z)))
    dv = np.array(vals["conn1"]) - np.array(vals["state"])
    lo, hi = np.percentile(dv, [2.5, 97.5])
    print("\nΔ|d|(conn1−state) = %+.3f SD=%.4f 95%%[%+.3f,%+.3f] P(Δ>0)=%.2f"
          % (dv.mean(), dv.std(ddof=1), lo, hi, float((dv > 0).mean())))
    excl = (lo > 0) or (hi < 0)
    if excl and dv.mean() >= 0.13:
        verdict = "T1 同期可判劣于"
    elif excl and dv.mean() < 0:
        verdict = "T3 方向反了"
    else:
        verdict = "T2 降级为不可判"
    print("判据(plans/322 §三)：%s" % verdict)
    res["_delta"] = {"mean": float(dv.mean()), "sd": float(dv.std(ddof=1)),
                     "ci": [float(lo), float(hi)]}
    res["verdict"] = verdict
    res["historical_delta"] = 0.251
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
