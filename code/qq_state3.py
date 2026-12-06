"""P70：`state` 第三批空 fill 的落点判定（`plans/324`）。"""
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
OUT = ROOT / "results" / "qq_state3.json"
AXES = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
BATCHES = [("s1_base_n140", "12-05 19:18"), ("p68_state_200", "12-06 07:10"),
           ("p70_state_200", "12-06 08:10")]


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    byw = defaultdict(list)
    for r in d["human"]:
        byw[r["w"]].append(r["x"])
    H = np.array([x for v in byw.values() for x in v], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    out = {}
    zs = {}
    print("%-18s %-12s %6s  %s" % ("批", "时段", "|d|", " ".join("%7s" % a for a in AXES)))
    for tag, when in BATCHES:
        try:
            M = feats_tag(tag)
        except FileNotFoundError:
            print("⚠ 缺 %s" % tag)
            continue
        z = (M.mean(0) - mu) / sd
        zs[tag] = z
        out[tag] = {"when": when, "n": int(len(M)), "l2": round(float(np.linalg.norm(z)), 4),
                    "z": [round(float(v), 4) for v in z],
                    "S1_z": round(float(z[2]), 4), "Bc_z": round(float(z[5]), 4)}
        print("%-18s %-12s %6.3f  %s" % (tag, when, np.linalg.norm(z),
                                         " ".join("%+7.2f" % v for v in z)))
    if "p70_state_200" not in zs:
        print("P70 批缺失，无法判定")
        return 1
    s1, bc = float(zs["p70_state_200"][2]), float(zs["p70_state_200"][5])
    print("\nP70: S1 z=%+.3f  Bc z=%+.3f" % (s1, bc))
    if 0.30 <= s1 <= 0.55 and 0.10 <= bc <= 0.36:
        v = "U1 P68批是新常态（state已迁移）"
    elif 0.00 <= s1 <= 0.20 and 0.45 <= bc <= 0.70:
        v = "U2 P68批是一次偏移（老落点是常态）"
    else:
        v = "U3 不可判（漂移疑似随机，state不适合作基准）"
    print("判据(plans/324 §三)：%s" % v)
    for prev in ("s1_base_n140", "p68_state_200"):
        if prev in zs:
            a, b = zs[prev], zs["p70_state_200"]
            cos = float(a @ b / np.linalg.norm(a) / np.linalg.norm(b))
            print("  P70 vs %-16s 夹角 %.1f°" % (prev, float(np.degrees(np.arccos(np.clip(cos, -1, 1))))))
    out["verdict"] = v
    # 三批的轴间离散
    arr = np.array([out[t]["z"] for t in out if t in zs])
    out["_cross_batch_sd"] = {a: round(float(v), 4) for a, v in zip(AXES, arr.std(0, ddof=1))} if len(arr) > 1 else {}
    print("\n三批跨批 SD：" + " ".join("%s %.3f" % (a, v) for a, v in out["_cross_batch_sd"].items()))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
