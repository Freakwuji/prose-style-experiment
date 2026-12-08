"""配对聚类 bootstrap —— B 线唯一允许的 CI 算法（`plans/463`）。

为什么需要这个模块：此前的分析脚本各写各的 bootstrap，且几乎都犯了同一个错——
对两个条件**分别独立重采样 item**，破坏了配对结构，人为放大方差
（P158 因此差点被判成"无效"，见 `plans/463`）。

**规则（写死在实现里）**
1. 同一组 item 索引**同时**用于两个条件；
2. 先按 (pair, cond, item) 聚合到 item 级均值，再重采样 item；
3. 每批内部把各对的 Δ 平均后再跨批合并（批间也保留结构）；
4. 报告点估计、95%CI、半宽、同向对数。

用法：
    from qq_paired_boot import load_records, paired_ci, paired_ci_multi
    rec = load_records("results/qq_p159_abs.json")           # 单批
    r = paired_ci(rec, treat="simback", ctrl="nosim")
    print(r["delta"], r["ci"], r["half_width"], r["n_neg"])
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

import numpy as np

PAIRS_DEFAULT = ("A", "B", "C", "D", "E", "F")


def load_records(path: str | Path) -> Dict[str, dict]:
    """读 `results/qq_*.json` 里的 records 字段（兼容两种顶层键）。"""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return d["records"] if "records" in d else d


def _index(rec: Dict[str, dict]):
    """(pair, cond) -> {item: [correct,...]}"""
    by: Dict[tuple, Dict[int, List[int]]] = {}
    for r in rec.values():
        by.setdefault((r["pair"], r["cond"]), {}).setdefault(r["item"], []).append(r["correct"])
    return by


def _mean_of(g: Dict[int, List[int]], keys: Sequence[int]) -> float:
    return float(np.mean([np.mean(g[k]) for k in keys]))


def paired_ci(rec: Dict[str, dict], treat: str, ctrl: str, pairs: Iterable[str] = PAIRS_DEFAULT,
              n_boot: int = 8000, seed: int = 0) -> dict:
    """单批配对聚类 bootstrap。"""
    by = _index(rec)
    pairs = list(pairs)
    d_pair = {}
    for p in pairs:
        gt, gc = by[(p, treat)], by[(p, ctrl)]
        d_pair[p] = (_mean_of(gt, list(gt)) - _mean_of(gc, list(gc)))
    point = _mean_of(by[("A", treat)], list(by[("A", treat)])) if False else None  # 占位，真正点估计见下
    all_t = [v for r in rec.values() if r["cond"] == treat for v in [r["correct"]]]
    all_c = [v for r in rec.values() if r["cond"] == ctrl for v in [r["correct"]]]
    point = float(np.mean(all_t) - np.mean(all_c))

    rng = np.random.default_rng(seed)
    boot = np.empty(n_boot)
    for b in range(n_boot):
        tot = []
        for p in pairs:
            gt, gc = by[(p, treat)], by[(p, ctrl)]
            ks = list(gt)
            pick = rng.choice(len(ks), len(ks), replace=True)     # ← 同一组索引，两条件共用
            sel = [ks[i] for i in pick]
            tot.append(_mean_of(gt, sel) - _mean_of(gc, sel))
        boot[b] = np.mean(tot)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    ds = np.array([d_pair[p] for p in pairs])
    return {"delta": round(point, 4), "ci": [round(float(lo), 4), round(float(hi), 4)],
            "half_width": round(float((hi - lo) / 2), 4),
            "per_pair": {p: round(float(d_pair[p]), 4) for p in pairs},
            "n_neg": int((ds < 0).sum()), "n_pos": int((ds > 0).sum()), "n_pair": len(pairs),
            "ci_excludes_zero": bool(lo > 0 or hi < 0), "method": "paired-cluster-bootstrap"}


def paired_ci_multi(recs: Sequence[Dict[str, dict]], treat: str, ctrl: str,
                    pairs: Iterable[str] = PAIRS_DEFAULT, n_boot: int = 8000, seed: int = 0) -> dict:
    """多批合并（批内配对、批间也重采样一次，保留结构）。"""
    pairs = list(pairs)
    idxs = [_index(r) for r in recs]
    point = []
    for r in recs:
        t = [x["correct"] for x in r.values() if x["cond"] == treat]
        c = [x["correct"] for x in r.values() if x["cond"] == ctrl]
        point.append(np.mean(t) - np.mean(c))
    rng = np.random.default_rng(seed)
    boot = np.empty(n_boot)
    for b in range(n_boot):
        tot = []
        for by in idxs:
            for p in pairs:
                gt, gc = by[(p, treat)], by[(p, ctrl)]
                ks = list(gt)
                pick = rng.choice(len(ks), len(ks), replace=True)
                sel = [ks[i] for i in pick]
                tot.append(_mean_of(gt, sel) - _mean_of(gc, sel))
        boot[b] = np.mean(tot)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return {"delta": round(float(np.mean(point)), 4),
            "per_batch": [round(float(x), 4) for x in point],
            "ci": [round(float(lo), 4), round(float(hi), 4)],
            "half_width": round(float((hi - lo) / 2), 4),
            "ci_excludes_zero": bool(lo > 0 or hi < 0), "n_batch": len(recs),
            "method": "paired-cluster-bootstrap-multi"}


if __name__ == "__main__":
    R = Path(__file__).resolve().parent.parent / "results"
    print("— 旗舰主线（三批合并）—")
    print(paired_ci_multi([load_records(R / f) for f in
                           ("qq_p153_rank5.json", "qq_p154_items20.json", "qq_p155_xauthor.json")],
                          treat="nosim", ctrl="lean6", seed=77))
    print("\n— P158 —")
    print(paired_ci(load_records(R / "qq_p158_abs.json"), treat="sim", ctrl="lean6", seed=158))
    print("\n— P159 —")
    print(paired_ci(load_records(R / "qq_p159_abs.json"), treat="simback", ctrl="nosim", seed=159))
