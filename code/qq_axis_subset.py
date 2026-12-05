"""P44：作者可分性 0.822 的轴子集分解（`plans/296`）。纯本地，0 次生成。"""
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
OUT = ROOT / "results" / "qq_axis_subset.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
SUBSETS = [("全7轴", AX),
           ("去Bc", [a for a in AX if a != "Bc"]),
           ("去Bc+ci", [a for a in AX if a not in ("Bc", "ci")]),
           ("内容子集 C/C2/O3c", ["C", "C2", "O3c"])]
SEED = 44


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    rows = [(r["w"], r["x"]) for r in d["human"]]
    Hf = np.array([x for _, x in rows], float)
    idx = {a: i for i, a in enumerate(AX)}
    byw, bya = defaultdict(list), defaultdict(list)
    for w, x in rows:
        byw[w].append(x)
        bya[w.split("/")[0]].append(x)
    W = {w: np.array(v, float) for w, v in byw.items()}
    A = {a: np.array(v, float) for a, v in bya.items()}
    rng = np.random.default_rng(SEED)
    out = {"subsets": {}}
    print("%-20s %6s %7s %7s %7s %7s" % ("轴集", "维度", "地板", "W-in", "A-out", "A-out 均值"))
    for name, axes in SUBSETS:
        cols = [idx[a] for a in axes]
        floor = half_auc(Hf[rng.permutation(len(Hf))][: len(Hf) // 2][:, cols],
                         Hf[rng.permutation(len(Hf))][: len(Hf) // 2][:, cols], 200)
        # 地板用两次独立随机抽样（同分布）
        a1 = Hf[rng.permutation(len(Hf))][: 1000][:, cols]
        a2 = Hf[rng.permutation(len(Hf))][: 1000][:, cols]
        floor = half_auc(a1, a2, 200)
        # W-in：同作者不同作品，抽 30 对
        byw_a = defaultdict(list)
        for w in W:
            byw_a[w.split("/")[0]].append(w)
        cand = []
        for a, ws in byw_a.items():
            for i in range(len(ws)):
                for j in range(i + 1, len(ws)):
                    cand.append((ws[i], ws[j]))
        pick = rng.choice(len(cand), min(30, len(cand)), replace=False)
        win = [half_auc(W[cand[k][0]][:, cols], W[cand[k][1]][:, cols], 100) for k in pick]
        win = [v for v in win if v == v]
        # A-out：3 对
        aout = []
        ks = sorted(A)
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                aout.append(half_auc(A[ks[i]][:, cols], A[ks[j]][:, cols], 200))
        out["subsets"][name] = {"axes": axes, "floor": float(floor),
                                "win_median": float(np.median(win)),
                                "aout": [float(v) for v in aout],
                                "aout_mean": float(np.mean(aout))}
        print("%-20s %6d %7.3f %7.3f %7.3f   %s"
              % (name, len(axes), floor, np.median(win), np.mean(aout),
                 " ".join("%.3f" % v for v in aout)))
    base = out["subsets"]["全7轴"]["aout_mean"]
    drops = {k: base - v["aout_mean"] for k, v in out["subsets"].items()}
    print("\n相对全 7 轴的 A-out 下降：%s" % {k: round(v, 3) for k, v in drops.items()})
    floors = [v["floor"] for v in out["subsets"].values()]
    a1 = all(0.45 <= f <= 0.55 for f in floors)
    a2 = drops["去Bc"] > 0.05
    a3 = out["subsets"]["内容子集 C/C2/O3c"]["aout_mean"] > 0.75
    print("判据(plans/296 §三)：A1 地板健全=%s（%s） | A2 去Bc降>0.05=%s（%.3f） | A3 内容子集>0.75=%s（%.3f）"
          % (a1, " ".join("%.3f" % f for f in floors), a2, drops["去Bc"], a3,
             out["subsets"]["内容子集 C/C2/O3c"]["aout_mean"]))
    out["criteria"] = {"A1": bool(a1), "A2": bool(a2), "A3": bool(a3),
                       "drops": {k: float(v) for k, v in drops.items()}}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
