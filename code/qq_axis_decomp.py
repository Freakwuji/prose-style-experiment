"""P65：`long2` 包效应的**轴层面分解**（`plans/320`）。纯本地，无生成。

按 `plans/231 §十一` 硬规则：**只报各轴 z 位移与平方贡献份额，不判"某轴是主因"**。
"""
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
OUT = ROOT / "results" / "qq_axis_decomp.json"
AXES = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
ARMS = [("lean6", "p62L_200"), ("8key", "p63_8k_200"), ("9key", "p62K_200")]


def zvec(mats: dict) -> dict:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.array([x for v in byw.values() for x in v], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    out = {}
    for name, tag in mats.items():
        M = feats_tag(tag)
        z = (M.mean(0) - mu) / sd
        out[name] = {"z": z, "l2": float(np.linalg.norm(z))}
    return out


def main() -> int:
    base = zvec(dict(ARMS))
    res = {"arms": {}, "steps": {}}
    print("%-8s %6s  %s" % ("臂", "|d|", " ".join("%7s" % a for a in AXES)))
    for name, _ in ARMS:
        z = base[name]["z"]
        print("%-8s %6.3f  %s" % (name, base[name]["l2"], " ".join("%+7.2f" % v for v in z)))
        res["arms"][name] = {"l2": round(base[name]["l2"], 6),
                             "z": [round(float(v), 6) for v in z]}
    print()
    steps = [("8key", "lean6", "dense+zeroana 步"),
             ("9key", "8key", "long2 步"),
             ("9key", "lean6", "包整体")]
    for a, b, desc in steps:
        dz = base[a]["z"] - base[b]["z"]
        sq = dz ** 2
        share = sq / sq.sum()
        print("%-22s Δ|d|=%+.3f  各轴Δz: %s" % (desc, base[a]["l2"] - base[b]["l2"],
                                                " ".join("%s%+.2f" % (x, v) for x, v in zip(AXES, dz))))
        print("%-22s 平方贡献份额: %s" % ("", " ".join("%s%.0f%%" % (x, 100 * s) for x, s in zip(AXES, share))))
        res["steps"][desc] = {"dz": [round(float(v), 6) for v in dz],
                              "share": {x: round(float(s), 4) for x, s in zip(AXES, share)},
                              "delta_l2": round(float(base[a]["l2"] - base[b]["l2"]), 6)}
    tops = {k: max(v["share"].items(), key=lambda kv: kv[1])[0] for k, v in res["steps"].items()}
    print("\n份额最大的轴（仅供描述，**不得据此断言主因**，plans/231 §十一）：")
    for k, v in tops.items():
        print("  %-22s %s（%.0f%%）" % (k, v, 100 * res["steps"][k]["share"][v]))
    res["_note"] = "只描述份额，不作主因归因（plans/231 §十一硬规则）"
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
