"""骨架扫描：对任意批算 7 轴 z、|d|、S1 z、确定性 AUC。空 fill 架构层比较用。

用法：python -X utf8 code/qq_skel_sweep.py c1s_150 c1f_150 c1g_150 c1i_150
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
from qq_feat_cache import feats_tag  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_skel_sweep.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REFS = {"state 空fill": 1.800, "chain 空fill": 1.972, "plain 空fill": 2.006,
        "conn1 空fill": 2.051, "conn2 空fill": 2.230, "conn 空fill": 4.625}
SPLITS = 100


def main(argv: list[str]) -> int:
    tags = argv[1:]
    if not tags:
        print(__doc__)
        return 2
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    works = [np.array(v, float) for v in byw.values()]
    H = np.vstack(works)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    res = {}
    print("%-12s %6s %8s %8s %8s   %s" % ("批", "n", "|d|", "S1_z", "AUC", "七轴 z"))
    for t in tags:
        try:
            M = feats_tag(t)
        except FileNotFoundError:
            print("%-12s 缺" % t)
            continue
        z = (M.mean(0) - mu) / sd
        res[t] = {"n": len(M), "l2": float(np.linalg.norm(z)),
                  "z": {a: float(v) for a, v in zip(AX, z)},
                  "auc": float(half_auc(M, H, SPLITS))}
        print("%-12s %6d %8.3f %+8.2f %8.4f   %s"
              % (t, res[t]["n"], res[t]["l2"], res[t]["z"]["S1"], res[t]["auc"],
                 " ".join("%s%+.2f" % (a, res[t]["z"][a]) for a in AX)), flush=True)
    if len(res) > 1:
        l2 = np.array([v["l2"] for v in res.values()])
        print("\n|d| 极差 = %.3f（MDE 0.13）" % (l2.max() - l2.min()))
    print("\n参照（空 fill，`plans/310`）：" + " ｜ ".join("%s %.3f" % (k, v) for k, v in REFS.items()))
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
