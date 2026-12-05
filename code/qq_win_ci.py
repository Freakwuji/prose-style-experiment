"""P34：把"同作者可分性"钉死（`plans/286`）。纯本地。

A-out / W-in / W-self 的半拆 AUC，三档 min_chunks，作品对级 + 作品级双重 bootstrap CI。
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from qq_author_auc import half_auc  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_win_ci.json"
MINC = (5, 10, 20)
NPAIR = 300
PAIR_REPS = 40
BOOT = 1000
SEED = 20261205


def load(clean_only: bool):
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        if clean_only and not r["clean"]:
            continue
        byw[r["w"]].append(r["x"])
    return {w: np.array(xs, float) for w, xs in byw.items()}


def boot_ci(vals, rng, reps=BOOT):
    v = np.asarray(vals, float)
    meds = [float(np.median(rng.choice(v, len(v), replace=True))) for _ in range(reps)]
    return float(np.percentile(meds, 2.5)), float(np.percentile(meds, 97.5))


def run(works, minc: int, clean_only: bool) -> dict:
    rng = np.random.default_rng(SEED)
    ws = [w for w in sorted(works) if len(works[w]) >= minc]
    if len(ws) < 4:
        return {"min_chunks": minc, "n_works": len(ws), "note": "作品太少"}
    same, diff, per_work = [], [], defaultdict(list)
    # 同作者对 / 异作者对
    for _ in range(NPAIR * 3):
        a, b = rng.choice(len(ws), 2, replace=False)
        wa, wb = ws[a], ws[b]
        is_same = wa.split("/")[0] == wb.split("/")[0]
        (same if is_same else diff).append((wa, wb))
        if len(same) >= NPAIR and len(diff) >= NPAIR:
            break
    def eval_pairs(pairs):
        out = []
        for wa, wb in pairs:
            v = half_auc(works[wa], works[wb], PAIR_REPS)
            if v == v:
                out.append(v)
                per_work[wa].append(v)
                per_work[wb].append(v)
        return out
    win = eval_pairs(same)
    aout = eval_pairs(diff)
    # W-self：每部作品前半 vs 后半
    wself = []
    for w in ws:
        X = works[w]
        h = len(X) // 2
        if h >= 10:
            v = half_auc(X[:h], X[h:], PAIR_REPS)
            if v == v:
                wself.append(v)
    res = {"min_chunks": minc, "clean_only": clean_only, "n_works": len(ws)}
    for name, vals in (("A-out", aout), ("W-in", win), ("W-self", wself)):
        if not vals:
            res[name] = None
            continue
        lo, hi = boot_ci(vals, np.random.default_rng(SEED + 1))
        res[name] = {"n": len(vals), "median": float(np.median(vals)),
                     "mean": float(np.mean(vals)), "q1": float(np.percentile(vals, 25)),
                     "q3": float(np.percentile(vals, 75)), "ci": [lo, hi]}
    # 作品级 bootstrap（更宽的 CI，按作品重抽样）
    keys = sorted(per_work)
    if len(keys) >= 4 and win:
        meds = []
        rng2 = np.random.default_rng(SEED + 2)
        for _ in range(BOOT):
            pick = rng2.choice(len(keys), len(keys), replace=True)
            vals = [v for i in pick for v in per_work[keys[i]]]
            if vals:
                meds.append(float(np.median(vals)))
        res["W-in_ci_worklevel"] = [float(np.percentile(meds, 2.5)),
                                    float(np.percentile(meds, 97.5))]
    return res


def main() -> int:
    out = {"note": "plans/286 P34；作品对重叠 ⇒ CI 以作品级为宽者为准", "runs": []}
    for clean in (False, True):
        works = load(clean)
        tag = "干净稿" if clean else "全量"
        print("=== %s：%d 部作品 ===" % (tag, len(works)))
        print("%-6s %6s %7s %7s %-18s %-18s" % ("minch", "作品", "A-out", "W-in", "W-in 对级CI", "W-in 作品级CI"))
        for minc in MINC:
            r = run(works, minc, clean)
            out["runs"].append({**r, "clean_only": clean})
            a = r.get("A-out") or {}
            w = r.get("W-in") or {}
            print("%-6d %6d %7.3f %7.3f %-18s %-18s" % (
                minc, r["n_works"], a.get("median", float("nan")), w.get("median", float("nan")),
                "%.3f–%.3f" % tuple(w.get("ci", [float("nan")] * 2)),
                "%.3f–%.3f" % tuple(r.get("W-in_ci_worklevel", [float("nan")] * 2))))
            ws = r.get("W-self") or {}
            print("       W-self 中位 %.3f（n=%d）   A-out CI %.3f–%.3f"
                  % (ws.get("median", float("nan")), ws.get("n", 0), *a.get("ci", [0, 0])))
        print()

    # 判据
    wins = [r["W-in"]["median"] for r in out["runs"] if r.get("W-in")]
    s1 = (max(wins) - min(wins)) <= 0.05 if wins else False
    cis = [r["W-in_ci_worklevel"] for r in out["runs"] if r.get("W-in_ci_worklevel")]
    covers = any(lo <= 0.823 <= hi for lo, hi in cis)
    below = all(hi < 0.823 for _, hi in cis)
    print("判据(plans/286 §三)：S1 三档极差≤0.05=%s（极差 %.3f） | S2 CI 覆盖 0.823=%s | S3 全部<%s=%s"
          % (s1, (max(wins) - min(wins)) if wins else float("nan"), covers, 0.823, below))
    out["criteria"] = {"S1": bool(s1), "S2_covers_0823": bool(covers), "S3_below": bool(below),
                       "win_range": [min(wins), max(wins)] if wins else None}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
