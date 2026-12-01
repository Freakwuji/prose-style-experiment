# -*- coding: utf-8 -*-
"""M 系列：人类自带带宽 + 长度对齐 + 比值判据重排（零生成）。

只读主项目，只写 analysis_ext/out/。
用法：python analysis_ext/m_ext.py [--pilot]

修订记录（v2，2026-12-01 19:55）：v1 的臂名解析只认 `s1l_r1` 式，导致 r6b 与
r7–r10 被并成整批、跨臂混算。v2 增加 `a-combat-r1` 式，并按 (批, 臂) 分组。
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(ROOT / "refs" / "zenodo-24432833" / "core" / "code" / "analysis"))

import measure_batch as mb                                    # noqa: E402
from calibrate_stratum import build_pools, load_hexie         # noqa: E402
from run_batch import author_windows                          # noqa: E402
from split_liucixin import SRC, split_works                   # noqa: E402

RES = ROOT / "results"
BATCHES = ["r6b", "r7", "r8", "r9", "r10", "r11", "r12", "r13"]
KEYS = ["字数", "段数", "段均长", "逗号/句", "句长CV", "引号%", "D", "stance", "emphatic", "char_ttr"]
SEED = 20261201
B = 2000
TRUNC = 1000
QS = (5, 25, 50, 75, 95)

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

P1 = re.compile(r"^(?P<arm>[a-z])-(?P<scene>[a-z]+)-r(?P<rep>\d+)$")
P2 = re.compile(r"^s(?P<scene>\d+)(?P<arm>[a-z])(?:_r(?P<rep>\d+))?$")


def parse_name(stem: str):
    m = P1.match(stem) or P2.match(stem)
    if not m:
        return ("?", "?")
    return (m.group("arm"), m.group("scene"))


def nchars(t) -> int:
    return len(re.sub(r"\s+", "", str(t)))


def load_humans():
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    hum = author_windows(pools.get("hold_out_nums", []), by) + load_hexie()
    return hum, build_pools()["Q0"]


def rows_of(texts, pool, trunc=None):
    return [mb.axes(t if trunc is None else t[:trunc], pool) for t in texts]


def selfband(hrows, pop, band, N, rng, n_grid=(4, 6, 8, 10, 14)):
    """人类假批次：比值分布 + 用同一 P10–P90 带判的带外轴数。"""
    arr = {k: np.array([r[k] for r in hrows], float) for k in KEYS}
    ratio, outcnt = {}, {}
    for n in n_grid:
        ratios = {k: [] for k in KEYS}
        cnts = []
        for _ in range(B):
            idx = rng.choice(N, n, replace=False)
            c = 0
            for k in KEYS:
                med = float(np.median(arr[k][idx]))
                ratios[k].append(med / pop[k] if pop[k] else np.nan)
                if med < band[k][0] or med > band[k][1]:
                    c += 1
            cnts.append(c)
        ratio[n] = {k: [float(np.nanpercentile(ratios[k], q)) for q in QS] for k in KEYS}
        v = np.array(cnts)
        outcnt[n] = {"mean": round(float(v.mean()), 3), "median": float(np.median(v)),
                     "p90": float(np.percentile(v, 90)), "max": int(v.max()),
                     "share_ge1": round(float((v >= 1).mean()), 3),
                     "share_ge2": round(float((v >= 2).mean()), 3)}
    return ratio, outcnt


def summarize(rows, band):
    med = {k: float(np.median([r[k] for r in rows])) for k in KEYS}
    return med, [k for k in KEYS if med[k] < band[k][0] or med[k] > band[k][1]]


def rank_arms(arms, pop, rband_by_n, scopes=(("all", KEYS), ("no_chars", [k for k in KEYS if k != "字数"]))):
    """rband_by_n[tag][n][axis] = [lo, hi]；带必须与臂的 n 匹配，否则小 n 被苛待、大 n 被放水。"""
    out = {}
    for key, rec in arms.items():
        n = rec["n"]
        for tag, medkey in (("raw", "median"), ("trunc", "median_trunc")):
            for sname, keys in scopes:
                dev, fail = {}, []
                for k in keys:
                    base = pop[tag][k]
                    r = rec[medkey][k] / base if base else float("nan")
                    dev[k] = round(float(r), 3)
                    lo, hi = rband_by_n[tag][n][k]
                    if r < lo or r > hi:
                        fail.append(k)
                out.setdefault(f"{tag}|{sname}", {})[key] = {
                    "n": n, "dev": dev, "fail": fail, "n_fail": len(fail),
                    "n_axes": len(keys),
                    "mean_abs_log": round(float(np.mean([abs(np.log(dev[k])) for k in keys if dev[k] > 0])), 4),
                }
    for tag in out:
        out[tag] = dict(sorted(out[tag].items(), key=lambda kv: (kv[1]["n_fail"], kv[1]["mean_abs_log"])))
    return out


def main() -> int:
    pilot = "--pilot" in sys.argv
    t0 = time.time()
    hum, pool = load_humans()
    print(f"[load] 人类窗 {len(hum)} 篇，池 vocab={len(pool['vocab'])}")

    k = min(40, len(hum))
    t1 = time.time()
    rows_of(hum[:k], pool)
    per = (time.time() - t1) / k
    print(f"TIME_ESTIMATE {per*1000:.1f} ms/篇 → 全体 raw+trunc ≈ {per*2*len(hum):.0f}s")
    if pilot:
        return 0

    rng = np.random.default_rng(SEED)
    N = len(hum)
    hrows, hrows_t = rows_of(hum, pool), rows_of(hum, pool, TRUNC)
    pop = {"raw": {k: float(np.median([r[k] for r in hrows])) for k in KEYS},
           "trunc": {k: float(np.median([r[k] for r in hrows_t])) for k in KEYS}}
    band = {k: [float(np.percentile([r[k] for r in hrows], 10)),
                float(np.percentile([r[k] for r in hrows], 90))] for k in KEYS}
    rd_raw, oc_raw = selfband(hrows, pop["raw"], band, N, rng)
    rd_t, oc_t = selfband(hrows_t, pop["trunc"], band, N, rng)
    hlen = [nchars(t) for t in hum]
    print(f"[S1] 人类 {time.time()-t1:.1f}s  人类带外轴数 n=6 mean={oc_raw[6]['mean']} P(>=1)={oc_raw[6]['share_ge1']}")

    arms = {}
    reps = {}
    for b in BATCHES:
        d = RES / f"samples_{b}"
        files = sorted(d.glob("*.md"))
        if not files:
            print(f"!! {d} 无样本，跳过")
            continue
        texts = [f.read_text(encoding="utf-8", errors="replace") for f in files]
        raw, tr = rows_of(texts, pool), rows_of(texts, pool, TRUNC)
        for i, f in enumerate(files):
            a, sc = parse_name(f.stem)
            key = f"{b}/{a}"
            rec = arms.setdefault(key, {"batch": b, "arm": a, "rows": []})
            rec["rows"].append({"stem": f.stem, "scene": sc, "chars": nchars(texts[i]),
                                **raw[i], **{"t_" + x: tr[i][x] for x in KEYS}})
            reps.setdefault(key, {}).setdefault(sc, 0)
            reps[key][sc] += 1
        print(f"[S2] {b}: {len(files)} 份 → 臂 {sorted({parse_name(f.stem)[0] for f in files})}")

    for key, rec in arms.items():
        med, ob = summarize(rec["rows"], band)
        medt, obt = summarize([{x[2:] if x.startswith("t_") else x: r[x] for x in r} for r in rec["rows"]], band)
        rec["median"], rec["out_band"], rec["n_out"] = med, ob, len(ob)
        rec["median_trunc"], rec["out_band_trunc"], rec["n_out_trunc"] = medt, obt, len(obt)
        rec["n"] = len(rec["rows"])
        rec["chars_median"] = float(np.median([r["chars"] for r in rec["rows"]]))
        rec["reps_per_scene"] = reps[key]
        rec.pop("rows_tmp", None)

    rband = {"raw": {n: {k: [rd_raw[n][k][0], rd_raw[n][k][4]] for k in KEYS} for n in rd_raw},
             "trunc": {n: {k: [rd_t[n][k][0], rd_t[n][k][4]] for k in KEYS} for n in rd_t}}
    ranks = rank_arms(arms, pop, rband)

    out = {
        "meta": {"seed": SEED, "B": B, "trunc": TRUNC, "batches": BATCHES, "version": "v2",
                 "dispersion": "pstdev", "ratio_basis": "median(batch)/median(human_all)",
                 "ratio_band": "P5-P95 of human pseudo-batch medians, n=6", "pipeline": "python analysis_ext/m_ext.py"},
        "human": {"n": N, "len_med": float(np.median(hlen)), "len_p10": float(np.percentile(hlen, 10)),
                  "len_p90": float(np.percentile(hlen, 90)), "len_max": int(max(hlen)),
                  "pop_median": pop, "band_p10_p90": band},
        "human_selfband": {"ratio_dist_raw": rd_raw, "outband_count_raw": oc_raw,
                           "ratio_dist_trunc": rd_t, "outband_count_trunc": oc_t},
        "arms": arms, "ratio_band_p5_p95": rband, "rank": ranks,
    }
    # 行明细单独存，避免主文件过大
    rows_out = {k: v.pop("rows") for k, v in out["arms"].items()}
    (OUT / "m_ext_rows.json").write_text(json.dumps(rows_out, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "m_ext.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n写入 {OUT/'m_ext.json'} 与 m_ext_rows.json  用时 {time.time()-t0:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
