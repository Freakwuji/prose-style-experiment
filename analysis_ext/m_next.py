# -*- coding: utf-8 -*-
"""M-2 检出限(MDE) / M-3 统一 n 的臂间可比 / M-4 判据×判者一致性。

零生成，只读 results/ 与 evals/，只写 analysis_ext/out/。
用法：python analysis_ext/m_next.py
"""
from __future__ import annotations

import json
import re
import sys
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "out"
sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(ROOT / "refs" / "zenodo-24432833" / "core" / "code" / "analysis"))

import measure_batch as mb                                    # noqa: E402
from calibrate_stratum import build_pools, load_hexie         # noqa: E402
from run_batch import author_windows                          # noqa: E402
from split_liucixin import SRC, split_works                   # noqa: E402

RES = ROOT / "results"
KEYS9 = ["段数", "段均长", "逗号/句", "句长CV", "引号%", "D", "stance", "emphatic", "char_ttr"]
SEED = 20261201
B = 2000
QS = (5, 50, 95)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def load_humans():
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    return author_windows(pools.get("hold_out_nums", []), by) + load_hexie(), build_pools()["Q0"]


def mde(hrows, pop, band, rng, ns=(4, 6, 8, 14), b=B):
    """各轴在各 n 下：批次中位需偏离人类中位多少倍，80% 的批次才会被判带外。"""
    arr = {k: np.array([r[k] for r in hrows], float) for k in KEYS9}
    N = len(hrows)
    out = {}
    for n in ns:
        res = {}
        for k in KEYS9:
            lo, hi = band[k]
            if lo <= 0:
                res[k] = {"mde": None, "why": "带下限为 0，比值不可定义"}
                continue
            logr = []
            for _ in range(b):
                idx = rng.choice(N, n, replace=False)
                med = float(np.median(arr[k][idx]))
                logr.append(np.log(med / pop[k]))
            logr = np.array(logr)
            llo, lhi = np.log(lo / pop[k]), np.log(hi / pop[k])

            def power(d):
                return float(np.mean((logr + d > lhi) | (logr + d < llo)))

            up = next((d for d in np.arange(0, 3.001, 0.005) if power(d) >= 0.8), None)
            dn = next((d for d in np.arange(0, 3.001, 0.005) if power(-d) >= 0.8), None)
            res[k] = {"mde_up": round(float(np.exp(up)), 3) if up is not None else None,
                      "mde_down": round(float(np.exp(-dn)), 3) if dn is not None else None,
                      "fpr_any": round(power(0.0), 4)}
        out[str(n)] = res
    return out


def nmatched(rows, j, bands4):
    """把每个臂按 n=4 重采样，用 n=4 的比值带判，得 pass 分布（9 轴，不含字数）。"""
    n = len(rows)
    if n == 4:
        subsets = [[0, 1, 2, 3]]
    else:
        seed_i = zlib.crc32(rows[0]["stem"].encode()) % 100000
        rng = np.random.default_rng(SEED + n * 7 + seed_i)
        subsets = [list(rng.choice(n, 4, replace=False)) for _ in range(B)]
    devs = []
    for sub in subsets:
        med = {k: float(np.median([rows[i]["t_" + k] for i in sub])) for k in KEYS9}
        f = sum(1 for k in KEYS9
                if not (bands4[k][0] <= med[k] / j["human"]["pop_median"]["trunc"][k] <= bands4[k][1]))
        devs.append(f)
    v = np.array(devs, float)
    return {"n": n, "n_sub": len(subsets), "mean": round(float(v.mean()), 3),
            "p5": float(np.percentile(v, 5)), "p95": float(np.percentile(v, 95)),
            "p_le2": round(float((v <= 2).mean()), 3), "p_ge5": round(float((v >= 5).mean()), 3)}


def arm_key(tag: str) -> str:
    """'s1e@r7' -> 'r7/e' ; 's1k_r2@r12' -> 'r12/k' ; 's2f@r8' -> 'r8/f'"""
    m = re.match(r"^s\d+([a-z])(?:_r\d+)?@(r\d+[a-z]?)$", tag)
    return f"{m.group(2)}/{m.group(1)}" if m else tag


def m4(j):
    key = json.loads((RES / "blind_keys" / "p12.json").read_text(encoding="utf-8"))
    ans = {}
    for f in sorted((ROOT / "evals" / "blind" / "p12").glob("ans_*.json")):
        ans[f.stem] = json.loads(f.read_text(encoding="utf-8"))
    per_q, by_opp, by_side = {}, {}, {}
    for q, meta in key.items():
        labels = meta["labels"]
        k_tags = {t for t in labels.values() if "@r12" in t}
        is_ctrl = bool(meta.get("control")) or len(k_tags) == 2
        k_side = [s for s, t in labels.items() if "@r12" in t]
        opp = [arm_key(t) for s, t in labels.items() if "@r12" not in t]
        picks = [a.get(q) for a in ans.values() if a.get(q)]
        n_k = sum(1 for p in picks if labels.get(p, "") in k_tags)
        per_q[q] = {"control": is_ctrl, "k_side": k_side, "opp": opp,
                    "n": len(picks), "k_won": n_k,
                    "picks": {p: picks.count(p) for p in set(picks)}}
        if not is_ctrl:
            for o in opp:
                d = by_opp.setdefault(o, {"n": 0, "k_won": 0})
                d["n"] += len(picks)
                d["k_won"] += n_k
            for s in k_side:
                d = by_side.setdefault(s, {"n": 0, "k_won": 0})
                d["n"] += len(picks)
                d["k_won"] += n_k
    # 判据预测：K 的 pass 数 vs 对手
    crit = j["rank"]["trunc|no_chars"]
    pairs = []
    for o, d in sorted(by_opp.items()):
        kf, of = crit["r12/k"]["n_fail"], crit[o]["n_fail"]
        pairs.append({"opp": o, "k_fail": kf, "opp_fail": of,
                      "pred_k_worse": kf > of, "pred_k_better": kf < of,
                      "obs_k_rate": round(d["k_won"] / d["n"], 3) if d["n"] else None,
                      "obs_k_won": d["k_won"], "obs_n": d["n"],
                      "direction_ok": (d["k_won"] / d["n"] < 0.5) == (kf > of) if d["n"] else None})
    return {"per_q": per_q, "by_opp": by_opp, "by_side": by_side, "pairs": pairs,
            "n_judges": len(ans)}


def main() -> int:
    j = json.loads((OUT / "m_ext.json").read_text(encoding="utf-8"))
    rows = json.loads((OUT / "m_ext_rows.json").read_text(encoding="utf-8"))
    hum, pool = load_humans()
    hrows = [mb.axes(t, pool) for t in hum]
    rng = np.random.default_rng(SEED)
    print(f"[load] 人类 {len(hum)} 窗；臂 {len(rows)} 个")

    m2 = mde(hrows, j["human"]["pop_median"]["raw"], j["human"]["band_p10_p90"], rng)
    print("[M-2] 检出限完成")

    bands4 = j["ratio_band_p5_p95"]["trunc"]["4"]
    m3 = {k: nmatched(v, j, bands4) for k, v in rows.items()}
    print("[M-3] 同 n 重采样完成")

    m4o = m4(j)
    print(f"[M-4] p12 判者 {m4o['n_judges']} 位，题 {len(m4o['per_q'])} 道")

    out = {"meta": {"seed": SEED, "B": B, "dispersion": "pstdev",
                    "mde_power": 0.8, "n_common": 4, "axes9": KEYS9,
                    "pipeline": "python analysis_ext/m_next.py"},
           "M2_mde": m2, "M3_nmatched": m3, "M4_judge": m4o,
           "human_ref_n4": j["human_selfband"]["outband_count_trunc"]["4"]}
    (OUT / "m_next.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"写入 {OUT/'m_next.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
