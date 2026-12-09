"""唯一权威 CI 计算：所有写进论文/台账/终稿的置信区间都从这里出。

## 为什么需要这个文件

同一个估计曾同时存在三套 CI（双向下沿出现 0.0583 / 0.0572 / 0.0542），
原因只是每次调用随手用了不同的 `seed` 与 `n_boot`。独立评审把这列为阻断项
（`docs/review-B线-2026-12-08.md` 第一轮问题 5）。本文件把口径钉死：

- 主口径：`qq_paired_boot.paired_ci` / `paired_ci_multi`，**n_boot=8000, seed=0**（库默认）
- 双向口径（对 + 篇）：本文件 `twoway`，**n_boot=8000, seed=0**
- 输出 `results/ci_canonical.json`，任何文档里的 CI 都必须与它逐位相同

用法：
    python -X utf8 code/qq_recompute_all.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import qq_paired_boot as PB  # noqa: E402

PAIRS = list(PB.PAIRS_DEFAULT)
NB, SEED = 8000, 0
OUT = ROOT / "results" / "ci_canonical.json"


def twoway(rec: dict, treat: str, ctrl: str, n_boot: int = NB, seed: int = SEED) -> dict:
    by: dict = {}
    for r in rec.values():
        by.setdefault((r["pair"], r["cond"]), {}).setdefault(r["item"], []).append(r["correct"])
    present = [p for p in PAIRS if (p, treat) in by and (p, ctrl) in by]
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_boot):
        tot = []
        for pi in rng.integers(0, len(present), len(present)):
            p = present[pi]
            gt, gc = by[(p, treat)], by[(p, ctrl)]
            ks = [k for k in gt if k in gc]
            if not ks:
                continue
            sel = [ks[i] for i in rng.integers(0, len(ks), len(ks))]
            tot.append(np.mean([np.mean(gt[k]) for k in sel]) - np.mean([np.mean(gc[k]) for k in sel]))
        if tot:
            out.append(float(np.mean(tot)))
    lo, hi = np.percentile(out, [2.5, 97.5])
    return {"delta": round(float(np.mean(out)), 4),
            "ci": [round(float(lo), 4), round(float(hi), 4)],
            "half_width": round(float((hi - lo) / 2), 4),
            "n_pairs_present": len(present)}


BATCHES = [
    ("P153", "qq_p153_rank5.json", "nosim", "lean6", "何夕(篇0-19)"),
    ("P154", "qq_p154_items20.json", "nosim", "lean6", "何夕(篇20-39)"),
    ("P155", "qq_p155_xauthor.json", "nosim", "lean6", "王晋康"),
    ("P158", "qq_p158_abs.json", "sim", "lean6", "何夕"),
    ("P159", "qq_p159_abs.json", "simback", "nosim", "何夕"),
    ("P161", "qq_p161_abs.json", "simoff", "simback", "何夕"),
    ("P162", "qq_p162_abs.json", "simlen", "simoff", "何夕"),
    ("P163", "qq_p163_abs.json", "orphan", "simlen", "何夕"),
]
FILES = ("qq_p153_rank5.json", "qq_p154_items20.json", "qq_p155_xauthor.json")


def main() -> int:
    res: dict = {"meta": {"n_boot": NB, "seed": SEED,
                          "method": "paired cluster bootstrap (qq_paired_boot) + two-way (pair+item)",
                          "note": "任何文档中的 CI 必须与本文件逐位相同"}}
    recs = {}
    for key, f, treat, ctrl, who in BATCHES:
        p = ROOT / "results" / f
        if not p.exists():
            continue
        rec = PB.load_records(p)
        if not rec:
            continue
        pairs_ok = {r["pair"] for r in rec.values()}
        if len(pairs_ok) < len(PAIRS):
            res[key] = {"status": "in_progress", "n_call": len(rec),
                        "pairs_present": sorted(pairs_ok), "treat": treat, "ctrl": ctrl}
            print("%-5s 未完成（%d/6 对，%d 条）" % (key, len(pairs_ok), len(rec)))
            continue
        recs[key] = rec
        r = PB.paired_ci(rec, treat, ctrl, pairs=PAIRS, n_boot=NB, seed=SEED)
        t = twoway(rec, treat, ctrl)
        res[key] = {"status": "done", "reference_author": who, "treat": treat, "ctrl": ctrl,
                    "n_call": len(rec), "acc": {k: round(float(np.mean(
                        [x["correct"] for x in rec.values() if x["cond"] == k])), 4)
                        for k in (treat, ctrl)},
                    "delta": r["delta"], "ci_item": r["ci"], "hw_item": r["half_width"],
                    "ci_twoway": t["ci"], "hw_twoway": t["half_width"],
                    "n_pos": r["n_pos"], "n_neg": r["n_neg"], "per_pair": r["per_pair"]}
        print("%-5s Δ %+.4f | 篇 %s (%.4f) | 双向 %s (%.4f)"
              % (key, r["delta"], r["ci"], r["half_width"], t["ci"], t["half_width"]))

    # 合并估计
    if all(k in recs for k in ("P153", "P154", "P155")):
        tri = [recs["P153"], recs["P154"], recs["P155"]]
        pooled = PB.paired_ci_multi(tri, "nosim", "lean6", pairs=PAIRS, n_boot=NB, seed=SEED)
        # ⚠️ 键必须加批次命名空间：P153 / P154 / P155 的记录键同为 A|lean6|00|0|MH，
        # 直接 update 会让后一批覆盖前一批（曾把 7200 条算成 4800 条，双向 CI 因此偏窄）。
        merged: dict = {}
        for bi, r in enumerate(tri):
            for k, v in r.items():
                merged["%d|%s" % (bi, k)] = v
        tt = twoway(merged, "nosim", "lean6")
        res["POOLED3"] = {"batches": ["P153", "P154", "P155"], "n_call": sum(len(r) for r in tri),
                          "delta": pooled["delta"], "ci_item": pooled["ci"],
                          "hw_item": pooled["half_width"], "ci_twoway": tt["ci"],
                          "hw_twoway": tt["half_width"], "per_batch": pooled["per_batch"]}
        print("三批合并 Δ %+.4f | 篇 %s (%.4f) | 双向 %s (%.4f)" % (
            pooled["delta"], pooled["ci"], pooled["half_width"], tt["ci"], tt["half_width"]))

        hx = PB.paired_ci_multi(tri[:2], "nosim", "lean6", pairs=PAIRS, n_boot=NB, seed=SEED)
        _m2 = {}
        for bi, r in enumerate(tri[:2]):
            for k, v in r.items():
                _m2["%d|%s" % (bi, k)] = v
        hxt = twoway(_m2, "nosim", "lean6")
        res["HEXI2"] = {"batches": ["P153", "P154"], "n_call": len(tri[0]) + len(tri[1]),

                        "delta": hx["delta"], "ci_item": hx["ci"], "hw_item": hx["half_width"],
                        "ci_twoway": hxt["ci"], "hw_twoway": hxt["half_width"]}
        print("何夕两批合并 Δ %+.4f | 篇 %s (%.4f) | 双向 %s (%.4f)" % (
            hx["delta"], hx["ci"], hx["half_width"], hxt["ci"], hxt["half_width"]))


    # 后加实验也走同一入口（**不进八批台账**，只供 CI 溯源）
    for _key, _f, _treat, _ctrl in (("P166", "qq_p166_pilot_glm.json", "simoff", "simback"),
                                    ("P167", "qq_p167_p480b.json", "c_hi", "c_lo"),
                                    ("C1", "qq_c1_judge.json", "treat", "ctrl")):
        _p = ROOT / "results" / _f
        if not _p.exists():
            continue
        _rec = json.loads(_p.read_text(encoding="utf-8"))["records"]
        if _key == "P166":   # 585 有效口径：截断条目（pick == "?"）先剔除
            _rec = {k: v for k, v in _rec.items() if v.get("pick") in ("甲", "乙")}
        _ci = PB.paired_ci(_rec, _treat, _ctrl, pairs=PAIRS, n_boot=NB, seed=SEED)
        _ct = twoway(_rec, _treat, _ctrl, n_boot=NB, seed=SEED)
        res[_key] = {"batches": [_key], "n_call": len(_rec), "treat": _treat, "ctrl": _ctrl,
                     "delta": round(float(_ci["delta"]), 4),
                     "ci_item": [round(float(x), 4) for x in _ci["ci"]],
                     "ci_twoway": [round(float(x), 4) for x in _ct["ci"]],
                     "note": "后加实验，不进八批台账；与 results/%s 的主字段须逐位一致" % _f}

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
