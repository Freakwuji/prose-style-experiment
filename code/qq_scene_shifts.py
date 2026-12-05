"""P4b：方向翻转的机制（`plans/256`）。纯本地，0 次生成调用。

`plans/252` 发现场景 1 的方向搬到场景 4 会跌破 0.5（符号反转）。本脚本回答：
这是"机器在两场景的偏移方向相反"（机制 A），还是"协方差不同、学到不同判别轴"（机制 B）。

做法：七轴上机器相对人类的标准化均值差 d_k = (mean_m - mean_h)/sd_h，
比较各场景偏移向量之间的余弦相似度。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_scene_shifts.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]

BATCHES = [
    ("场景1 seam2_1", "seam2_1", None),
    ("场景4 s4_base_ref", "s4_base_ref", None),
    ("场景4 zero_seam2s4", "zero_seam2s4", None),
    ("场景2", "v_seam2", "2"),
    ("场景3", "v_seam2", "3"),
    ("场景5", "v_seam2", "5"),
]


def load_batch(tag: str, scene: str | None):
    d = POOL / tag
    fs = sorted(d.glob("*.md"))
    if scene:
        fs = [p for p in fs if p.name.startswith("s%sc" % scene)]
    rows = []
    for p in fs:
        r = json.loads(p.with_suffix(".json").read_text(encoding="utf-8")) if p.with_suffix(".json").exists() else None
        rows.append((p, r))
    return rows


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu_h, sd_h = H.mean(0), H.std(0, ddof=1)
    sd_h[sd_h == 0] = 1.0
    print("人类基准 %d 块" % len(H))
    print("七轴人类均值：" + "  ".join("%s %.2f" % (k, v) for k, v in zip(AX, mu_h)))

    vecs = {}
    print("\n%-20s %5s | " % ("批次", "n") + " ".join("%7s" % k for k in AX))
    # 机器特征直接复用已存 JSON：six_arms/pool 里每份都有七轴？没有则现算
    import sys
    sys.path.insert(0, str(ROOT / "code"))
    import band_twoside as B

    for name, tag, scene in BATCHES:
        d2 = POOL / tag
        fs = sorted(d2.glob("*.md"))
        if scene:
            fs = [p for p in fs if p.name.startswith("s%sc" % scene)]
        if not fs:
            continue
        M = np.array([[float(B.feat(p.read_text(encoding="utf-8-sig"))[k]) for k in AX] for p in fs], float)
        dv = (M.mean(0) - mu_h) / sd_h
        vecs[name] = dv
        print("%-20s %5d | " % (name, len(M)) + " ".join("%+7.2f" % v for v in dv))

    print("\n偏移向量余弦相似度：")
    names = list(vecs)
    print("%-20s" % "" + "".join("%9s" % n[:8] for n in names))
    cos = {}
    for i, a in enumerate(names):
        row = ""
        for j, b in enumerate(names):
            c = float(vecs[a] @ vecs[b] / (np.linalg.norm(vecs[a]) * np.linalg.norm(vecs[b]) + 1e-12))
            cos[(a, b)] = round(c, 3)
            row += "%9.2f" % c
        print("%-20s" % a[:20] + row)

    s1 = "场景1 seam2_1"
    s4 = "场景4 s4_base_ref"
    key = cos[(s1, s4)]
    signs = [(k, s) for k, s in zip(AX, np.sign(vecs[s1] * vecs[s4]))]
    flipped = [k for k, s in signs if s < 0]
    print("\n场景1 vs 场景4：cos = %+.3f；符号相反的轴 %d 根：%s" % (key, len(flipped), flipped or "无"))

    c1 = key < 0
    c2 = key >= 0.3
    c3 = len(flipped) >= 3
    print("\n判据(plans/256 §三)：C1 cos<0=%s | C2 cos>=0.3(机制B)=%s | C3 反号轴>=3=%s" % (c1, c2, c3))
    if c1:
        print("  ⇒ 机制 A 成立：两场景机器稿相对人类的偏移方向近似相反。")
    elif c2:
        print("  ⇒ 机制 B：偏移方向相近但协方差不同，需分场景建模。")
    else:
        print("  ⇒ 混合：0 ≤ cos < 0.3，报区间。")

    OUT.write_text(json.dumps({"axes": AX, "human_mean": mu_h.round(3).tolist(),
                               "human_sd": sd_h.round(3).tolist(),
                               "shifts": {k: v.round(3).tolist() for k, v in vecs.items()},
                               "cos": {f"{a}|{b}": c for (a, b), c in cos.items()},
                               "s1_vs_s4": {"cos": key, "flipped_axes": flipped},
                               "criteria": {"C1_opposite": bool(c1), "C2_concept_diff": bool(c2),
                                            "C3_flipped_ge3": bool(c3)}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
