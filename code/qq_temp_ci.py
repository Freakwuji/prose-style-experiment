"""P110 补算：两臂色散的自助法 95% CI（判断 ΔS=-0.371 是否可与 0 区分）。

不重跑特征（用 `results/qq_temp_feats.json` 缓存）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

WIN = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
CACHE = ROOT / "results" / "qq_temp_feats.json"
OUT = ROOT / "results" / "qq_temp_lever.json"
N = 100
ARMS = ["t30_100", "s1_lean6_200"]
B = 800


def disp(Z):
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    return float(D[iu].mean())


def main() -> int:
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack(list(H.values()))
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    rng = np.random.default_rng(11)
    res = json.loads(OUT.read_text(encoding="utf-8"))
    boots = {}
    for tag in ARMS:
        rows = [cache[k] for k in cache if k.startswith(tag + "|")][:N]
        Z = (np.array(rows, float) - mu) / sd
        obs = disp(Z)
        vals = []
        for _ in range(B):
            idx = rng.choice(len(Z), len(Z), True)
            vals.append(disp(Z[idx]))
        lo, hi = np.percentile(vals, [2.5, 97.5])
        boots[tag] = {"n": len(Z), "obs": obs, "ci": [float(lo), float(hi)]}
        print("  %-16s n=%d 色散 %.3f  95%%CI [%.3f, %.3f]" % (tag, len(Z), obs, lo, hi))
    a, b = boots["t30_100"], boots["s1_lean6_200"]
    dd = a["obs"] - b["obs"]
    print("\nΔS = %+.3f（0.30 − 0.85）；CI 是否重叠：%s"
          % (dd, not (a["ci"][1] < b["ci"][0] or b["ci"][1] < a["ci"][0])))
    print("人类色散带上界 4.038；TEMP 0.30 是否仍在其上：%s" % (a["obs"] > 4.038))
    res["_bootstrap"] = boots
    res["_delta_ci_overlap"] = bool(not (a["ci"][1] < b["ci"][0] or b["ci"][1] < a["ci"][0]))
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
