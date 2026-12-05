"""P61：历史 `|d|` 判定的自审（`plans/316`）。配对双层 bootstrap。"""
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
OUT = ROOT / "results" / "qq_l2_audit.json"
PAIRS = [
    ("A1", "s1_nobare_200", "s1_base_n140", "nobare −0.508"),
    ("A2", "s1_nob_nb2_200", "s1_base_n140", "nobare+nb2 −0.616"),
    ("A3", "c_lean6_150", "c_base_150", "配方跨骨架 −0.216"),
    ("A4", "s1_lean6_h2_200", "s1_lean6_200", "head v2 使 |d| 变差"),
]
REPS = 60
N_M = 200
SEED = 61


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    works = [np.array(v, float) for v in byw.values()]
    nw = len(works)
    need = sorted({t for _, a, b, _ in PAIRS for t in (a, b)})
    mats = {}
    for t in need:
        try:
            mats[t] = feats_tag(t)
            print("载入 %-20s %d 篇" % (t, len(mats[t])), flush=True)
        except FileNotFoundError:
            print("⚠ 缺 %s" % t)
    rng = np.random.default_rng(SEED)
    boots = {k: [] for k in range(len(PAIRS))}
    for _ in range(REPS):
        H = np.vstack([works[i] for i in rng.integers(0, nw, nw)])
        mu, sd = H.mean(0), H.std(0, ddof=1)
        for i, (_, a, b, _) in enumerate(PAIRS):
            if a not in mats or b not in mats:
                continue
            la = float(np.linalg.norm((mats[a][rng.integers(0, len(mats[a]), N_M)].mean(0) - mu) / sd))
            lb = float(np.linalg.norm((mats[b][rng.integers(0, len(mats[b]), N_M)].mean(0) - mu) / sd))
            boots[i].append(la - lb)
    res = {}
    print("\n%-4s %-26s %8s %8s %20s %6s" % ("代号", "被检", "Δ点估", "ΔSD", "95%区间", "判定"))
    for i, (code, a, b, desc) in enumerate(PAIRS):
        v = np.array(boots[i])
        if v.size == 0:
            continue
        lo, hi = np.percentile(v, [2.5, 97.5])
        surv = (lo > 0) or (hi < 0)
        res[code] = {"a": a, "b": b, "desc": desc, "delta": float(v.mean()),
                     "sd": float(v.std(ddof=1)), "ci": [float(lo), float(hi)],
                     "survives": bool(surv)}
        print("%-4s %-26s %+8.3f %8.4f   [%+.3f,%+.3f] %6s"
              % (code, desc, v.mean(), v.std(ddof=1), lo, hi, "活" if surv else "撤回"))
    n_surv = sum(1 for r in res.values() if r["survives"])
    print("\n活下来 %d / %d" % (n_surv, len(res)))
    res["_summary"] = {"n_survive": n_surv, "n_total": len(res)}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
