"""P59：`|d|` 的误差棒（`plans/314`）。纯本地，双层 bootstrap。"""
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
OUT = ROOT / "results" / "qq_l2_boot.json"
LEAN = ["lean6_b2_200", "lean6_b3_200", "s1_lean6_200"]
LONG2 = ["r8k_long2_b3_200", "r8k_long2_b4_200", "r8k_long2_200", "b_conn_long2"]
REPS = 60
N_M = 200
SEED = 59


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    works = [np.array(v, float) for v in byw.values()]
    nw = len(works)
    mats = {}
    for name, tags in (("lean6", LEAN), ("long2", LONG2)):
        mats[name] = np.vstack([feats_tag(t) for t in tags])
        print("%-6s 合并 %d 篇（%d 批）" % (name, len(mats[name]), len(tags)), flush=True)
    rng = np.random.default_rng(SEED)
    vals = {k: [] for k in mats}
    for k in range(REPS):
        H = np.vstack([works[i] for i in rng.integers(0, nw, nw)])
        mu, sd = H.mean(0), H.std(0, ddof=1)
        for name, M in mats.items():
            Mb = M[rng.integers(0, len(M), N_M)]
            vals[name].append(float(np.linalg.norm((Mb.mean(0) - mu) / sd)))
        if (k + 1) % 20 == 0:
            print("  %d/%d" % (k + 1, REPS), flush=True)
    res = {}
    for name, v in vals.items():
        a = np.array(v)
        res[name] = {"mean": float(a.mean()), "sd": float(a.std(ddof=1)),
                     "ci": [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]}
        print("%-6s |d|=%.3f SD=%.4f 95%%[%.3f,%.3f]" % (name, a.mean(), a.std(ddof=1),
                                                         *np.percentile(a, [2.5, 97.5])))
    dv = np.array(vals["long2"]) - np.array(vals["lean6"])
    lo, hi = np.percentile(dv, [2.5, 97.5])
    print("Δ|d| = %+.3f SD=%.4f 95%%[%+.3f,%+.3f] P(Δ<0)=%.2f"
          % (dv.mean(), dv.std(ddof=1), lo, hi, float((dv < 0).mean())))
    sd_single = max(res["lean6"]["sd"], res["long2"]["sd"])
    l1 = sd_single <= 0.065
    l2 = sd_single > 0.10
    l3 = lo <= 0 <= hi
    print("\n判据(plans/314 §三)：L1 SD≤0.065=%s（实测 %.4f） | L2 SD>0.10=%s | L3 Δ区间含0=%s"
          % (l1, sd_single, l2, l3))
    res["_delta"] = {"mean": float(dv.mean()), "sd": float(dv.std(ddof=1)),
                     "ci": [float(lo), float(hi)], "p_neg": float((dv < 0).mean())}
    res["criteria"] = {"L1": bool(l1), "L2": bool(l2), "L3": bool(l3), "sd_single": float(sd_single)}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
