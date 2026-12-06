"""P69：**骨架实测特征的跨时段漂移**——检验 `plans/322` 的"操纵强度随时段变"（`plans/323`）。纯本地。"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_feat_cache import feats_tag  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_skeleton_drift.json"
AXES = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]

# 同一骨架、两个不同时段的空 fill 批
PAIRS = {
    "state": ("s1_base_n140", "p68_state_200"),
    "conn1": ("cn1_200", "p68_conn1_200"),
}


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.array([x for v in byw.values() for x in v], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    res = {}
    print("%-8s %-20s %6s  %s" % ("骨架", "批", "|d|", " ".join("%7s" % a for a in AXES)))
    for skel, (a, b) in PAIRS.items():
        zs = {}
        for tag in (a, b):
            M = feats_tag(tag)
            z = (M.mean(0) - mu) / sd
            zs[tag] = z
            print("%-8s %-20s %6.3f  %s" % (skel, tag, float(np.linalg.norm(z)),
                                            " ".join("%+7.2f" % v for v in z)))
        dz = zs[b] - zs[a]
        print("%-8s %-20s %6s  %s" % ("", "Δ(后−前)", "",
                                      " ".join("%+7.2f" % v for v in dz)))
        res[skel] = {"a": a, "b": b,
                     "z_a": [round(float(v), 4) for v in zs[a]],
                     "z_b": [round(float(v), 4) for v in zs[b]],
                     "dz": [round(float(v), 4) for v in dz],
                     "abs_dz": [round(float(abs(v)), 4) for v in dz]}
        print()
    ax = {k: np.array([abs(v) for v in res[k]["dz"]]) for k in res}
    print("%-10s %s" % ("轴", " ".join("%7s" % a for a in AXES)))
    print("%-10s %s" % ("state |Δz|", " ".join("%7.2f" % v for v in ax["state"])))
    print("%-10s %s" % ("conn1 |Δz|", " ".join("%7.2f" % v for v in ax["conn1"])))
    print()
    # 同向 vs 反向：两个骨架在同一时段是否一起漂
    agree = [bool(np.sign(res["state"]["dz"][i]) == np.sign(res["conn1"]["dz"][i]))
             for i in range(7)]
    print("两骨架 Δz 同号（=共同时段效应）: %s"
          % " ".join("%s%s" % (a, "✓" if g else "✗") for a, g in zip(AXES, agree)))
    print("同号 %d / 7" % sum(agree))
    print("\n最大单轴漂移：state %s %.2f ｜ conn1 %s %.2f"
          % (AXES[int(ax["state"].argmax())], ax["state"].max(),
             AXES[int(ax["conn1"].argmax())], ax["conn1"].max()))
    res["_meta"] = {"note": "|Δz| 是同一骨架两批之间的轴漂移；不是效应量",
                    "n_axes_same_sign": int(sum(agree))}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
