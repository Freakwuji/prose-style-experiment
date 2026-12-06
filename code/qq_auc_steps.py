"""P74：把 `|d|` 台阶翻译成 **AUC 台阶**——空 fill vs lean6 在"人机可分性"上差多少，且是否跨块一致（`plans/328`）。"""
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
OUT = ROOT / "results" / "qq_auc_steps.json"
REPS = 30

GROUPS = {
    "空fill": ["s1_base_n140", "p68_state_200", "p70_state_200"],
    "lean6": ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200"],
    "8键": ["p62L_200", "p63_8k_200"],
    "9键": ["p64K_200", "p72K_200"],
}


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.vstack([np.array(v, float) for v in byw.values()])
    print("%-8s %-18s %4s %9s" % ("组", "批", "n", "AUC"))
    res = {}
    for g, tags in GROUPS.items():
        for t in tags:
            try:
                M = feats_tag(t)
            except FileNotFoundError:
                print("%-8s %-18s  缺" % (g, t))
                continue
            if len(M) == 0:
                continue
            auc = half_auc(H, M, REPS, seed=abs(hash(t)) % 9973)
            res.setdefault(g, []).append(float(auc))
            print("%-8s %-18s %4d %9.4f" % (g, t, len(M), auc))
    print("\n=== 组内合并（批间均值 ± SD）与组间差 ===")
    stat = {}
    for g, v in res.items():
        v = np.array(v)
        stat[g] = (v.mean(), v.std(ddof=1) if len(v) > 1 else float("nan"), len(v))
        print("%-8s n=%d  AUC 均值 %.4f  SD %.4f" % (g, len(v), v.mean(), stat[g][1]))
    for a, b in (("空fill", "lean6"), ("lean6", "8键"), ("lean6", "9键")):
        if a in stat and b in stat:
            print("  %s → %s  ΔAUC = %+.4f" % (a, b, stat[b][0] - stat[a][0]))
    print("\n参考：人类带 0.762–0.876；机器 0.80–0.85；A-out 0.822")
    OUT.write_text(json.dumps({"per_batch": res,
                               "group_mean": {k: {"mean": float(v[0]), "sd": float(v[1]), "n": int(v[2])}
                                              for k, v in stat.items()}}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
