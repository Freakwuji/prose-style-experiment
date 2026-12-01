# -*- coding: utf-8 -*-
"""M-5：比值判据下的检出限、判者位置偏置、以及"35 元人评"能检出多大的差别。

零生成。只读 analysis_ext/out/*.json 与 results/blind_keys/p12.json + evals/blind/p12/ans_*。
用法：python analysis_ext/m_valid.py
产出：out/m_valid.json、M2-结论.md、M-决策.md
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "out"
RES = ROOT / "results"
sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(ROOT / "refs" / "zenodo-24432833" / "core" / "code" / "analysis"))

import measure_batch as mb                                    # noqa: E402
from calibrate_stratum import build_pools, load_hexie         # noqa: E402
from run_batch import author_windows                          # noqa: E402
from split_liucixin import SRC, split_works                   # noqa: E402

SEED, B = 20261201, 2000
KEYS = ["段数", "段均长", "逗号/句", "句长CV", "D", "stance", "char_ttr"]
ND = NormalDist()
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def load_humans():
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    return author_windows(pools.get("hold_out_nums", []), by) + load_hexie(), build_pools()["Q0"]


def mde_ratio(hrows, rng, ns=(4, 6, 8, 14)):
    """在比值判据（P5–P95 of 人类假批次）下，需要偏移多少倍才 80% 判出。"""
    arr = {k: np.array([r[k] for r in hrows], float) for k in KEYS}
    N = len(hrows)
    out = {}
    for n in ns:
        res = {}
        for k in KEYS:
            pop = float(np.median(arr[k]))
            lr = np.array([np.log(float(np.median(arr[k][rng.choice(N, n, replace=False)])) / pop)
                           for _ in range(B)])
            lo, hi = np.percentile(lr, 5), np.percentile(lr, 95)

            def power(d):
                return float(np.mean((lr + d > hi) | (lr + d < lo)))

            up = next((d for d in np.arange(0, 2.001, 0.0025) if power(d) >= 0.8), None)
            dn = next((d for d in np.arange(0, 2.001, 0.0025) if power(-d) >= 0.8), None)
            res[k] = {"sd_log": round(float(lr.std(ddof=0)), 4),
                      "sd_pct": round(float((np.exp(lr.std(ddof=0)) - 1) * 100), 1),
                      "ratio_band": [round(float(np.exp(lo)), 3), round(float(np.exp(hi)), 3)],
                      "mde_up": round(float(np.exp(up)), 3) if up is not None else None,
                      "mde_down": round(float(np.exp(-dn)), 3) if dn is not None else None}
        out[str(n)] = res
    return out


def judge_bias():
    key = json.loads((RES / "blind_keys" / "p12.json").read_text(encoding="utf-8"))
    ans = {}
    for f in sorted((ROOT / "evals" / "blind" / "p12").glob("ans_*.json")):
        ans[f.stem] = json.loads(f.read_text(encoding="utf-8"))
    ctrl_n = ctrl_a = 0
    by_side = {}
    for q, meta in key.items():
        labels = meta["labels"]
        picks = [a.get(q) for a in ans.values() if a.get(q)]
        if meta.get("control"):
            ctrl_n += len(picks)
            ctrl_a += sum(1 for p in picks if p == "甲")
            continue
        k_side = [s for s, t in labels.items() if "@r12" in t][0]
        k_won = sum(1 for p in picks if "@r12" in labels.get(p, ""))
        d = by_side.setdefault(k_side, {"n": 0, "k_won": 0})
        d["n"] += len(picks)
        d["k_won"] += k_won
    beta = ctrl_a / ctrl_n if ctrl_n else None
    ci_lo = 1 - 0.05 ** (1 / ctrl_n) if ctrl_n else None      # Clopper-Pearson 单侧 95% 下限
    return {"control_n": ctrl_n, "control_pick_jia": ctrl_a, "bias_point": beta,
            "bias_ci_low": round(ci_lo, 3) if ci_lo else None,
            "p_null": round(0.5 ** ctrl_n, 6) if ctrl_n else None,
            "by_side": by_side, "n_judges": len(ans)}


def power_n(delta, alpha=0.05, power=0.8, sided=2):
    z_a = ND.inv_cdf(1 - alpha / sided)
    z_b = ND.inv_cdf(power)
    return math.ceil(((z_a + z_b) ** 2) * 0.25 / delta ** 2)


def main() -> int:
    j = json.loads((OUT / "m_ext.json").read_text(encoding="utf-8"))
    hum, pool = load_humans()
    hrows = [mb.axes(t, pool) for t in hum]
    rng = np.random.default_rng(SEED)
    print(f"[load] 人类 {len(hum)} 窗")
    m5a = mde_ratio(hrows, rng)
    print("[M-5a] 比值判据检出限完成")
    m5b = judge_bias()
    print(f"[M-5b] 控制题 {m5b['control_n']} 次判，选甲 {m5b['control_pick_jia']} 次")
    u = {}
    for delta in (0.05, 0.10, 0.15, 0.20, 0.25, 0.35):
        u[f"{delta:.2f}"] = {"n_one_sided": power_n(delta, sided=1), "n_two_sided": power_n(delta, sided=2)}
    budget = []
    for people, pairs in ((30, 12), (30, 20), (60, 12), (100, 12)):
        n_units = people * pairs
        delta = (ND.inv_cdf(0.975) + ND.inv_cdf(0.8)) * math.sqrt(0.25 / n_units)
        budget.append({"people": people, "pairs": pairs, "units": n_units,
                       "min_detect_p": round(0.5 + delta, 3)})
    out = {"meta": {"seed": SEED, "B": B, "alpha": 0.05, "power": 0.8,
                    "pipeline": "python analysis_ext/m_valid.py"},
           "M5a_mde_ratio": m5a, "M5b_judge_bias": m5b,
           "M5c_units_needed": u, "M5d_human_eval_budget": budget,
           "ref_band_old": j["human"]["band_p10_p90"]}
    (OUT / "m_valid.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"写入 {OUT/'m_valid.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
