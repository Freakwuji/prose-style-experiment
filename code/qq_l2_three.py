"""P63：三臂同期比较（lean6 / 8键 / 8键+long2），把 Δ 拆到 `long2` 单键（`plans/318`）。"""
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
OUT = ROOT / "results" / "qq_l2_three.json"
ARMS = [("lean6", "p62L_200"), ("8key", "p63_8k_200"), ("8key+long2", "p62K_200")]
REPS = 60
N_M = 200
SEED = 63


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    works = [np.array(v, float) for v in byw.values()]
    nw = len(works)
    mats = {}
    for name, tag in ARMS:
        try:
            mats[name] = feats_tag(tag)
        except FileNotFoundError:
            print("⚠ 缺 %s（%s）" % (name, tag))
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
        print("%-11s |d|=%.3f SD=%.4f 95%%[%.3f,%.3f]" % (name, a.mean(), a.std(ddof=1),
                                                          *np.percentile(a, [2.5, 97.5])))
    pairs = [("8key", "lean6", "dense+zeroana 的效应"),
             ("8key+long2", "8key", "long2 单键的效应"),
             ("8key+long2", "lean6", "P62 主对比（交叉验证）")]
    print("\n%-30s %8s %8s %20s %s" % ("对比", "Δ点估", "ΔSD", "95%区间", "判定"))
    out_pairs = {}
    for a, b, desc in pairs:
        if a not in vals or b not in vals:
            continue
        dv = np.array(vals[a]) - np.array(vals[b])
        lo, hi = np.percentile(dv, [2.5, 97.5])
        ver = "可判（排除 0）" if (lo > 0 or hi < 0) else "不可判（含 0）"
        out_pairs["%s-%s" % (a, b)] = {"desc": desc, "delta": float(dv.mean()),
                                       "sd": float(dv.std(ddof=1)),
                                       "ci": [float(lo), float(hi)]}
        print("%-30s %+8.3f %8.4f   [%+.3f,%+.3f] %s" % (desc, dv.mean(), dv.std(ddof=1), lo, hi, ver))
    e1 = None
    key = "8key+long2-8key"
    if key in out_pairs:
        p = out_pairs[key]
        e1 = (abs(p["delta"]) >= 0.13) and (p["ci"][0] > 0 or p["ci"][1] < 0)
        print("\n判据(plans/318 §三)：E1 long2 是主因=%s（|Δ|=%.3f，区间[%+.3f,%+.3f]）"
              % (e1, abs(p["delta"]), p["ci"][0], p["ci"][1]))
    res["_pairs"] = out_pairs
    res["criteria"] = {"E1": bool(e1) if e1 is not None else None}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
