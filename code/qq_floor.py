"""P38：给 0.762 门槛找人类锚点（`plans/290`）。纯本地，0 次生成。

统计量与 plans/248 一致：两池合并、200 次半拆 LDA AUC。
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
OUT = ROOT / "results" / "qq_floor.json"
SEED = 38
N_WIN = 60
N_SELF_SPLIT = 60


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw, bya = defaultdict(list), defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
        bya[r["w"].split("/")[0]].append(r["x"])
    W = {w: np.array(v, float) for w, v in byw.items()}
    A = {a: np.array(v, float) for a, v in bya.items()}
    rng = np.random.default_rng(SEED)
    out = {"statistic": "两池合并半拆 AUC（与 plans/248 一致）", "seed": SEED}

    # A-out：三个作者对
    print("=== A-out（三个作者对，200 次半拆）===")
    aout = []
    for i, a in enumerate(sorted(A)):
        for b in sorted(A)[i + 1:]:
            v = half_auc(A[a], A[b], 200)
            aout.append(v)
            print("  %s/%s  %.3f" % (a, b, v))
    out["A_out"] = {"pairs": aout, "mean": float(np.mean(aout))}
    print("  均值 %.3f\n" % float(np.mean(aout)))

    # W-in：同作者不同作品的合并 AUC
    print("=== W-in（同作者不同作品，%d 对，每对 100 次半拆）===" % N_WIN)
    bya_works = defaultdict(list)
    for w in W:
        bya_works[w.split("/")[0]].append(w)
    cand = []
    for a, ws in bya_works.items():
        for i in range(len(ws)):
            for j in range(i + 1, len(ws)):
                cand.append((ws[i], ws[j]))
    pick = rng.choice(len(cand), min(N_WIN, len(cand)), replace=False)
    win = []
    for k in pick:
        wa, wb = cand[k]
        v = half_auc(W[wa], W[wb], 100)
        if v == v:
            win.append(v)
    print("  n=%d  中位 %.3f  Q1 %.3f  Q3 %.3f  min/max %.3f/%.3f"
          % (len(win), np.median(win), np.percentile(win, 25), np.percentile(win, 75),
             min(win), max(win)))
    out["W_in"] = {"n": len(win), "median": float(np.median(win)),
                   "q1": float(np.percentile(win, 25)), "q3": float(np.percentile(win, 75)),
                   "min": float(min(win)), "max": float(max(win))}

    # W-self：每部作品（≥20 块）前一半 vs 后一半
    print("\n=== W-self（同作品前后半，>=20 块的作品）===")
    wself = []
    for w, X in W.items():
        h = len(X) // 2
        if h >= 10:
            v = half_auc(X[:h], X[h:], 100)
            if v == v:
                wself.append(v)
    if wself:
        print("  n=%d  中位 %.3f  Q1 %.3f  Q3 %.3f" % (len(wself), np.median(wself),
                                                    np.percentile(wself, 25),
                                                    np.percentile(wself, 75)))
        out["W_self"] = {"n": len(wself), "median": float(np.median(wself)),
                         "q1": float(np.percentile(wself, 25)),
                         "q3": float(np.percentile(wself, 75))}

    # 纯噪声地板：同一部作品随机对半，重复
    print("\n=== 噪声地板（单部作品随机对半，%d 次）===" % N_SELF_SPLIT)
    big = max(W, key=lambda w: len(W[w]))
    X = W[big]
    vals = []
    for _ in range(N_SELF_SPLIT):
        idx = rng.permutation(len(X))
        h = len(X) // 2
        v = half_auc(X[idx[:h]], X[idx[h:]], 50)
        if v == v:
            vals.append(v)
    print("  %s（%d 块）中位 %.3f  Q1 %.3f  Q3 %.3f" % (big, len(X), np.median(vals),
                                                    np.percentile(vals, 25),
                                                    np.percentile(vals, 75)))
    out["noise_floor"] = {"work": big, "n_chunks": len(X), "median": float(np.median(vals)),
                          "q1": float(np.percentile(vals, 25)), "q3": float(np.percentile(vals, 75))}

    # 判据
    f3 = max(abs(v - ref) for v, ref in zip(aout, [0.794, 0.831, 0.841])) <= 0.01
    w_in = out["W_in"]["median"]
    f1 = w_in < 0.762
    f2 = 0.762 <= w_in < 0.822
    print("\n判据(plans/290 §三)：F1 W-in<0.762=%s（W-in=%.3f） | F2 0.762<=W-in<0.822=%s | F3 复现=%s"
          % (f1, w_in, f2, f3))
    if f1:
        print("  ⇒ **0.762 的人类含义 = 同一作者两部作品之间的可分性**（原理上可达）")
    elif f2:
        print("  ⇒ 0.762 在 W-self 与 W-in 之间：含义是『比同作者换作品还近』⇒ 目标更严格")
    out["criteria"] = {"F1": bool(f1), "F2": bool(f2), "F3_repro": bool(f3),
                       "W_in_median": w_in, "threshold": 0.762}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
