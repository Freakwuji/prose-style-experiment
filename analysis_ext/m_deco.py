# -*- coding: utf-8 -*-
"""M-8：把"修饰密度族"放到真实人类分布上，检验它能否排序判读质量。

背景：项目 R14–R18 的结论是"平台"，判者自由文本只反复指向修饰密度（`code/probe_arms.py`）。
但项目的比较基准是 **4 篇人类参照**（s1–s4），数量太少，给不出分布。
本脚本用第一轮已建好的人类池（刘慈欣留出 + 何夕，1084 窗）算真正的 P10–P90，
再检验三种统计量对判读校正差（PROGRESS §十九/二十一）的排序能力：

  A 对称距离  dist = |log(臂中位 / 人类中位)| 超出带的部分
  B 单侧超额  excess = max(0, log(带外上界方向的那部分))   ← 假设"过多才伤"
  C 原始用量  ratio = 臂中位 / 人类中位

零生成，只读 results/samples_* 与人类池；只写 analysis_ext/out/。
用法：python analysis_ext/m_deco.py
"""
from __future__ import annotations

import json
import math
import re
import statistics as st
import sys
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "out"
RES = ROOT / "results"
sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(ROOT / "refs" / "zenodo-24432833" / "core" / "code" / "analysis"))

from calibrate_stratum import build_pools, load_hexie   # noqa: E402
from probe_arms import feats                            # noqa: E402
from run_batch import author_windows                    # noqa: E402
from split_liucixin import SRC, split_works             # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

KEYS = ("sim", "aa", "de")
SEED = 20261201
B = 2000
JUDGE = {"r7/e": 0.0, "r14/m1": 0.0, "r14/m2": 1.0, "r16/m3": -3.0, "r17/m4": -2.0,
         "r18/m5": 1.0, "r15/p0": -4.0}
ARMS = [("r7", "e"), ("r14", "m1"), ("r14", "m2"), ("r16", "m3"), ("r17", "m4"),
        ("r18", "m5"), ("r15", "p0")]


def load_humans():
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    return author_windows(pools.get("hold_out_nums", []), by) + load_hexie(), build_pools()["Q0"]


def pct(v, q):
    return float(np.percentile(v, q))


def spearman(x, y):
    def rank(a):
        idx = sorted(range(len(a)), key=lambda i: a[i])
        r = [0.0] * len(a)
        i = 0
        while i < len(idx):
            j = i
            while j + 1 < len(idx) and a[idx[j + 1]] == a[idx[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[idx[k]] = avg
            i = j + 1
        return r
    rx, ry = rank(x), rank(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else float("nan")


def boot_noise(vals, n=4):
    """人类里每次抽 n 篇、取中位，B 次，返回 log 尺度的 SD（n 篇一批的抽样噪声）。"""
    rng = np.random.default_rng(SEED)
    arr = np.asarray(vals, dtype=float)
    med = [float(np.median(arr[rng.integers(0, len(arr), n)])) for _ in range(B)]
    return float(np.std(np.log([m for m in med if m > 0])))


def main() -> int:
    hum, _ = load_humans()
    hf = [feats(t) for t in hum]
    band, hmed, hnoise = {}, {}, {}
    for k in KEYS:
        v = [f[k] for f in hf if f["chars"] > 300]
        band[k] = (pct(v, 10), pct(v, 90))
        hmed[k] = float(np.median(v))
        hnoise[k] = boot_noise(v, 4)

    rows = {}
    for batch, arm in ARMS:
        fs = [feats(p.read_text(encoding="utf-8", errors="replace"))
              for p in sorted((RES / f"samples_{batch}").glob(f"s*{arm}*.md"))]
        key = f"{batch}/{arm}"
        rec = {"n": len(fs), "judge_delta": JUDGE.get(key)}
        for k in KEYS:
            m = float(np.median([f[k] for f in fs]))
            lo, hi = band[k]
            lg = math.log(m / hmed[k]) if m > 0 and hmed[k] > 0 else float("nan")
            dist = 0.0
            if m > hi:
                dist = math.log(m / hi)
            elif m < lo:
                dist = math.log(lo / m)
            rec[k] = {"median": round(m, 3), "ratio": round(m / hmed[k], 3) if hmed[k] else None,
                      "log_dev": round(lg, 3), "sym_dist": round(dist, 3),
                      "excess": round(max(0.0, math.log(m / hi)) if m > hi else 0.0, 3)}
        rows[key] = rec

    # 结构分辨力：臂间 log 离散 / 人类 n=4 噪声
    reso = {}
    for k in KEYS:
        lg = [math.log(r[k]["median"] / hmed[k]) for r in rows.values()
              if r[k]["median"] and hmed[k]]
        reso[k] = {"sd_arm": round(st.pstdev(lg), 3), "noise_n4": round(hnoise[k], 3),
                   "ratio": round(st.pstdev(lg) / hnoise[k], 2) if hnoise[k] else None}

    # 三种统计量 × 判读校正差 的秩相关
    keys = [k for k in rows if rows[k]["judge_delta"] is not None]
    corr = {}
    for stat in ("sym_dist", "excess", "log_dev"):
        corr[stat] = {}
        for k in KEYS:
            x = [rows[a][k][stat] for a in keys]
            y = [rows[a]["judge_delta"] for a in keys]
            corr[stat][k] = round(spearman(x, y), 3)

    out = {"meta": {"pipeline": "python analysis_ext/m_deco.py", "boot": B, "seed": SEED,
                    "note": "人类池=刘慈欣留出+何夕窗；feats 复用 code/probe_arms.py",
                    "judge_delta_src": "PROGRESS §十九/二十一 的 校正差（E 视为 0 基准）"},
           "human": {"band_p10_p90": {k: [round(x, 3) for x in band[k]] for k in KEYS},
                     "median": {k: round(hmed[k], 3) for k in KEYS},
                     "noise_n4_log": {k: round(hnoise[k], 3) for k in KEYS},
                     "n_windows": len(hf)},
           "arms": rows, "resolution": reso, "spearman": corr}
    (OUT / "m_deco.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"人类窗 {len(hf)}；sim 中位 {hmed['sim']:.2f} 带 {band['sim'][0]:.2f}–{band['sim'][1]:.2f}")
    print(f"{'臂':<10}{'judge':>6}{'sim':>8}{'ratio':>7}{'sym':>7}{'exc':>7}{'aa':>8}{'de':>8}")
    for key, r in rows.items():
        print(f"{key:<10}{r['judge_delta']:>6.0f}{r['sim']['median']:>8.2f}{r['sim']['ratio']:>7.2f}"
              f"{r['sim']['sym_dist']:>7.2f}{r['sim']['excess']:>7.2f}{r['aa']['median']:>8.2f}{r['de']['median']:>8.2f}")
    print("分辨力（臂间SD/噪声n=4）：", {k: reso[k]["ratio"] for k in KEYS})
    print("Spearman(统计量, 判读校正差)：", corr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
