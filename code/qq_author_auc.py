"""P2：作者内可分性（`plans/251`）。纯本地，0 次生成调用。

问题：`0.823` 是人类作者**两两**的 AUC，但每边混了几十部作品。
它量的是"作者"，还是"单件作品"？

三个比较：
  A-out  不同作者、单件作品之间   —— 应复现 0.823 那一档
  W-in   同一作者、不同作品之间   —— 关键：若也高，0.823 不是文风一致性的标尺
  W-self 同一作品、前半 vs 后半   —— 一致性基线，应≈0.50

用法：
    python -X utf8 code/qq_author_auc.py
    python -X utf8 code/qq_author_auc.py --min-chunks 30 --reps 100
"""
from __future__ import annotations

import argparse
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_author_auc.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REPS = 200
SEED = 11


def rankauc(p, n) -> float:
    a = np.concatenate([p, n])
    r = np.argsort(np.argsort(a)) + 1.0
    rp = r[: len(p)]
    return float((rp.sum() - len(p) * (len(p) + 1) / 2) / (len(p) * len(n)))


def half_auc(A: np.ndarray, B: np.ndarray, reps: int = REPS, seed: int = SEED) -> float:
    """半拆拟合 LDA 方向、另一半检验；两侧各自取中位切分。"""
    if len(A) < 4 or len(B) < 4:
        return float("nan")
    rng = np.random.default_rng(seed)
    ha, hb = len(A) // 2, len(B) // 2
    vals = []
    for _ in range(reps):
        i, j = rng.permutation(len(A)), rng.permutation(len(B))
        a1, b1 = A[i[:ha]], B[j[:hb]]
        S = (np.cov(a1.T) + np.cov(b1.T)) / 2 + np.eye(A.shape[1]) * 1e-6
        mu = np.vstack([a1, b1]).mean(0)
        w = np.linalg.solve(S, a1.mean(0) - b1.mean(0))
        vals.append(rankauc((A[i[ha:]] - mu) @ w, (B[j[hb:]] - mu) @ w))
    return float(np.mean(vals))


def load(min_chunks: int, clean_only: bool):
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        if clean_only and not r["clean"]:
            continue
        byw[r["w"]].append(r["x"])
    works = {}
    for w, xs in byw.items():
        if len(xs) >= min_chunks:
            works[w] = np.array(xs, float)
    return works


def summarize(name: str, vals: list[float]) -> dict:
    vals = [v for v in vals if v == v]
    if not vals:
        return {"name": name, "n_pairs": 0}
    q = np.percentile(vals, [25, 50, 75])
    return {"name": name, "n_pairs": len(vals),
            "median": round(float(q[1]), 3),
            "q1": round(float(q[0]), 3), "q3": round(float(q[2]), 3),
            "mean": round(float(np.mean(vals)), 3),
            "min": round(float(np.min(vals)), 3), "max": round(float(np.max(vals)), 3)}


def run(min_chunks: int, clean_only: bool, reps: int) -> dict:
    works = load(min_chunks, clean_only)
    authors = defaultdict(list)
    for w in works:
        authors[w.split("/")[0]].append(w)
    label = ("干净稿" if clean_only else "全量") + " 块数≥%d" % min_chunks
    print("\n=== %s：%d 部作品，作者 %s ===" %
          (label, len(works), {a: len(v) for a, v in authors.items()}))

    aout, win, wself = [], [], []

    # 同作品内：前半 vs 后半（用固定切分，避免挑对）
    for w, X in works.items():
        h = len(X) // 2
        if h >= 10:
            v = half_auc(X[:h], X[h:], reps // 2)
            if v == v:
                wself.append(v)

    # 作品对
    ws = sorted(works)
    for i in range(len(ws)):
        for j in range(i + 1, len(ws)):
            wa, wb = ws[i], ws[j]
            aa, ab = wa.split("/")[0], wb.split("/")[0]
            v = half_auc(works[wa], works[wb], reps // 4 if reps >= 80 else reps)
            if v != v:
                continue
            (win if aa == ab else aout).append(v)

    print("\n%-8s %6s %7s %7s %7s %7s" % ("比较", "对数", "中位", "Q1", "Q3", "最小/最大"))
    rows = []
    for name, vals in (("A-out", aout), ("W-in", win), ("W-self", wself)):
        s = summarize(name, vals)
        rows.append(s)
        if s["n_pairs"]:
            print("%-8s %6d %7.3f %7.3f %7.3f   %.3f/%.3f" %
                  (s["name"], s["n_pairs"], s["median"], s["q1"], s["q3"], s["min"], s["max"]))
        else:
            print("%-8s %6d  ——" % (name, 0))

    c1 = any(s["name"] == "A-out" and 0.78 <= s.get("median", 0) <= 0.87 for s in rows)
    c2 = any(s["name"] == "W-self" and s.get("median", 1) <= 0.62 for s in rows)
    w_in = next((s for s in rows if s["name"] == "W-in"), {})
    c3 = w_in.get("median", 0) >= 0.75
    c3p = 0 < w_in.get("median", 1) < 0.68
    print("\n判据（plans/251 §三）：C1 A-out 落在0.78–0.87=%s | C2 W-self≤0.62=%s | C3 W-in≥0.75=%s | C3' W-in<0.68=%s"
          % (c1, c2, c3, c3p))
    if c3:
        print("  ⇒ **0.823 不能当作『文风一致性』的严格标尺**：同一作者不同作品之间同样可分。")
    elif c3p:
        print("  ⇒ 0.823 是公平的：机器 0.72 确实低于人类作者间可分性。")
    else:
        print("  ⇒ 落在 0.68–0.75 之间：报区间，判为不可判。")

    return {"label": label, "min_chunks": min_chunks, "clean_only": clean_only,
            "n_works": len(works), "authors": {a: len(v) for a, v in authors.items()},
            "rows": rows,
            "criteria": {"C1_aout_ok": c1, "C2_wself_ok": c2,
                         "C3_win_high": bool(c3), "C3p_win_low": bool(c3p)},
            "note": "作品对重叠 ⇒ 只报分布不报 p 值（plans/251 §四）"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-chunks", type=int, default=20)
    ap.add_argument("--reps", type=int, default=200)
    a = ap.parse_args()
    out = {"axes": AX, "reps": a.reps, "seed": SEED,
           "runs": [run(a.min_chunks, False, a.reps), run(a.min_chunks, True, a.reps)]}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
