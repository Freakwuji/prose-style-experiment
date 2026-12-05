"""P55：批间漂移的轴向分解（`plans/308`）。纯本地。"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_feat_cache import feats_tag  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_drift_axis.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
CONTENT = ["O3c", "O3", "C2"]
PROC = ["S1", "C", "Bc", "ci"]
GROUPS = {
    "8k+long2": ["b_conn_long2", "r8k_long2_200", "r8k_long2_b3_200", "r8k_long2_b4_200"],
    "lean6": ["s1_lean6_200", "lean6_b2_200", "lean6_b3_200"],
}
AUC_OLD = {"b_conn_long2": 0.7810, "r8k_long2_200": 0.7988, "r8k_long2_b3_200": 0.8151,
           "r8k_long2_b4_200": 0.8141, "s1_lean6_200": 0.8276, "lean6_b2_200": 0.7912,
           "lean6_b3_200": 0.8133}


def meta(tag: str) -> dict:
    fs = sorted((POOL / tag).glob("*.meta.json"))
    n_cjk, secs, hours = [], [], []
    for f in fs:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        n_cjk.append(d.get("n_cjk", 0))
        secs.append(d.get("seconds", 0.0))
        ts = d.get("generated_at", "")
        try:
            hours.append(datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z").hour
                         + datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S%z").minute / 60.0)
        except Exception:  # noqa: BLE001
            pass
    return {"n": len(fs), "n_cjk": float(np.mean(n_cjk)) if n_cjk else float("nan"),
            "secs": float(np.mean(secs)) if secs else float("nan"),
            "hour": float(np.mean(hours)) if hours else float("nan")}


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    zs, info = {}, {}
    for g, tags in GROUPS.items():
        for t in tags:
            M = feats_tag(t)
            zs[t] = (M.mean(0) - mu) / sd
            info[t] = meta(t)
            print("%-20s %s  z=%s" % (t, {k: round(v, 3) for k, v in info[t].items()},
                                      np.round(zs[t], 3)), flush=True)
    print("\n=== 配方内批间 SD（每轴） ===")
    per_recipe = {}
    for g, tags in GROUPS.items():
        Z = np.vstack([zs[t] for t in tags])
        s = Z.std(0, ddof=1)
        per_recipe[g] = s
        print("%-10s SD=%s" % (g, " ".join("%s:%.3f" % (a, v) for a, v in zip(AX, s))))
    S = np.mean([per_recipe[g] for g in per_recipe], axis=0)
    share = S ** 2 / (S ** 2).sum()
    print("\n%-6s %8s %8s" % ("轴", "批间SD", "份额"))
    for a, s, sh in zip(AX, S, share):
        print("%-6s %8.3f %7.1f%%  %s" % (a, s, 100 * sh, "内容" if a in CONTENT else "程序"))
    c_share = float(sum(sh for a, sh in zip(AX, share) if a in CONTENT))
    p_share = float(sum(sh for a, sh in zip(AX, share) if a in PROC))
    print("\n内容三轴(O3c,O3,C2) 份额 = %.1f%%" % (100 * c_share))
    print("程序四轴(S1,C,Bc,ci) 份额 = %.1f%%" % (100 * p_share))
    w1 = p_share >= 0.60
    w2 = c_share >= 0.60
    print("判据(plans/308 §三)：W1 漂移在排版(≥60%%程序轴)=%s | W2 漂移在内容(≥60%%内容轴)=%s" % (w1, w2))

    print("\n=== 探索性（n=7，不入结论）===")
    aucs = np.array([AUC_OLD[t] for g in GROUPS for t in GROUPS[g]])
    tags = [t for g in GROUPS for t in GROUPS[g]]
    for k in ("n_cjk", "secs", "hour"):
        v = np.array([info[t][k] for t in tags])
        ok = np.isfinite(v) & np.isfinite(aucs)
        r = float(np.corrcoef(v[ok], aucs[ok])[0, 1]) if ok.sum() > 2 else float("nan")
        print("  批 AUC vs 批均值 %-6s : r=%+.3f" % (k, r))
    z_norm = np.array([np.linalg.norm(zs[t]) for t in tags])
    print("  批 AUC vs 批 |d|       : r=%+.3f" % float(np.corrcoef(z_norm, aucs)[0, 1]))

    out = {"axis_sd": {a: float(s) for a, s in zip(AX, S)},
           "axis_share": {a: float(s) for a, s in zip(AX, share)},
           "content_share": c_share, "proc_share": p_share,
           "per_recipe_sd": {g: {a: float(v) for a, v in zip(AX, per_recipe[g])} for g in per_recipe},
           "z_means": {t: {a: float(v) for a, v in zip(AX, zs[t])} for t in zs},
           "batch_info": info, "criteria": {"W1": bool(w1), "W2": bool(w2)}}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
