"""P36：最优配方的残余偏移剖面（`plans/288`）。纯本地，0 次生成。

逐轴标准化偏移、份额、leave-one-axis-out 的 |d|。只报描述，不做"主因轴"判定。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_axis_profile.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
ARMS = ["s1_base_n140", "s1_nobare_200", "s1_lean6_200", "s1_lean6_long2_200", "seam2_1"]


def numkey(p: Path) -> int:
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def main(argv=None) -> int:
    arms = argv or ARMS
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    out = {"axes": AX, "human_mean": mu.tolist(), "human_sd": sd.tolist(), "arms": {}}
    for tag in arms:
        fs = sorted((POOL / tag).glob("*.md"), key=numkey)
        if not fs:
            continue
        M = np.array([[float(B.feat(p.read_text(encoding="utf-8-sig"))[k]) for k in AX] for p in fs], float)
        z = (M.mean(0) - mu) / sd
        l2 = float(np.linalg.norm(z))
        share = z ** 2 / max(float(z @ z), 1e-9)
        loo = {AX[j]: float(np.sqrt(max((z ** 2).sum() - z[j] ** 2, 0.0))) for j in range(len(AX))}
        top2 = np.argsort(-(z ** 2))[:2]
        l2_top2 = float(np.sqrt(max((z ** 2).sum() - (z[top2] ** 2).sum(), 0.0)))
        out["arms"][tag] = {"n": len(fs), "l2": l2, "z": z.tolist(), "share": share.tolist(),
                            "loo": loo, "l2_drop_top2": l2_top2,
                            "top2": [AX[i] for i in top2],
                            "top2_share": float(share[top2].sum())}
        print("\n%-22s n=%-4d |d|=%.3f" % (tag, len(fs), l2))
        print("  %-6s %8s %8s" % ("轴", "z(偏移)", "份额"))
        for j in np.argsort(-share):
            print("  %-6s %+8.2f %7.1f%%" % (AX[j], z[j], share[j] * 100))
        print("  前两轴：%s  合计份额 %.0f%%" % ("+".join(out["arms"][tag]["top2"]),
                                              out["arms"][tag]["top2_share"] * 100))
        print("  去掉两轴后 |d| = %.3f" % l2_top2)
        worst = max(loo.items(), key=lambda kv: kv[1])
        print("  leave-one-out 最高（=去掉它最省）：%s → |d|=%.3f" % (worst[0], worst[1]))

    best = "s1_lean6_200"
    if best in out["arms"]:
        a = out["arms"][best]
        w1 = a["top2_share"] >= 0.60
        w2 = a["top2_share"] < 0.45
        w3 = min(a["loo"].values()) > 1.00
        print("\n判据(plans/288 §三，以 %s 为准)：W1 集中(≥60%%)=%s | W2 不集中(<45%%)=%s | W3 单轴不足=%s"
              % (best, w1, w2, w3))
        print("  ⇒ 去掉贡献最大的一轴后，|d| 最低仍为 %.3f（参照线 1.272；门槛 AUC0.762 对应 |d| 约 0.87）"
              % min(a["loo"].values()))
        out["criteria"] = {"W1": bool(w1), "W2": bool(w2), "W3": bool(w3),
                           "best_arm": best, "min_loo_l2": min(a["loo"].values())}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
