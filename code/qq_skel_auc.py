"""P75：**骨架 × fill 的 AUC 矩阵**——人机可分性到底由骨架决定还是由 fill 决定（`plans/329`）。纯本地。"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from qq_feat_cache import feats_tag  # noqa: E402
from qq_author_auc import half_auc  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
OUT = ROOT / "results" / "qq_skel_auc.json"
REPS = 30

BASE = {
    "state": "s1_base_n140",
    "chain": "ch_base_150",
    "plain": "p_base_150",
    "conn": "c_base_150",
    "conn1": "cn1_200",
    "conn2": "cn2_200",
    "conn1s": "c1s_150",
    "conn1f": "c1f_150",
    "conn1g": "c1g_150",
    "conn1i": "c1i_150",
}
LEAN6 = {
    "state": "s1_lean6_200",
    "chain": "ch_lean6_150",
    "plain": "p_lean6_150",
    "conn": "c_lean6_150",
}


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    res = {"base": {}, "lean6": {}}
    for name, tbl in (("base", BASE), ("lean6", LEAN6)):
        print("=== fill = %s ===" % name)
        for skel, tag in tbl.items():
            try:
                M = feats_tag(tag)
            except FileNotFoundError:
                print("  %-8s 缺 %s" % (skel, tag))
                continue
            if len(M) < 4:
                print("  %-8s %s 样本不足(%d)" % (skel, tag, len(M)))
                continue
            auc = half_auc(H, M, REPS, seed=abs(hash(tag)) % 9973)
            res[name][skel] = {"tag": tag, "n": int(len(M)), "auc": float(auc)}
            print("  %-8s %-16s n=%3d  AUC=%.4f" % (skel, tag, len(M), auc))
        vals = np.array([v["auc"] for v in res[name].values()])
        if len(vals) > 1:
            print("  ⇒ 骨架间：均值 %.4f  范围 %.4f–%.4f  **极差 %.4f**  SD %.4f"
                  % (vals.mean(), vals.min(), vals.max(), vals.max() - vals.min(), vals.std(ddof=1)))
            res[name]["_spread"] = {"mean": float(vals.mean()), "min": float(vals.min()),
                                    "max": float(vals.max()), "range": float(vals.max() - vals.min()),
                                    "sd": float(vals.std(ddof=1)), "n_skel": int(len(vals))}
    print("\n=== 骨架 vs fill 的效应量比较 ===")
    b = res["base"]
    l = res["lean6"]
    common = [k for k in LEAN6 if k in b and k in l and isinstance(b[k], dict) and isinstance(l[k], dict)]
    if common:
        deltas = [l[k]["auc"] - b[k]["auc"] for k in common]
        print("  同骨架 base→lean6 的 ΔAUC（%d 个骨架）：%s"
              % (len(common), " ".join("%s %+.3f" % (k, l[k]["auc"] - b[k]["auc"]) for k in common)))
        print("  ⇒ fill 效应均值 %+.4f（范围 %+.4f ~ %+.4f）"
              % (float(np.mean(deltas)), min(deltas), max(deltas)))
    if "_spread" in b:
        print("  ⇒ 骨架效应（base fill 下）极差 %.4f、SD %.4f" % (b["_spread"]["range"], b["_spread"]["sd"]))
        print("  ⇒ **fill 效应 / 骨架效应 ≈ %.1f 倍**"
              % (abs(float(np.mean(deltas))) / max(b["_spread"]["sd"], 1e-6)) if common else "")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
