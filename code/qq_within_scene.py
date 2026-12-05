"""P4d：场景内方向是否稳定（`plans/258`）。纯本地，0 次生成调用。

`plans/252` 说"方向不可跨场景迁移"，`plans/256` 说场景 1 与场景 4 的偏移方向近乎相反。
但若**同一场景内**换配方就换方向，那"每场景一套方向"也不成立，只能降级为"每批次一套"。

三个层次：
  噪声底   同一批次随机半拆之间的 cos（纯抽样噪声）
  场景内   同场景不同配方批次之间的 cos
  跨场景   场景 1 vs 场景 4（已知约 -0.6）
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_within_scene.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
SEED = 47

S1 = ["seam2_1", "seam2_1_c2fill", "seam2_1_nosim", "seam2_1_sim12", "seam2_1_tight",
      "s1_base_s9100", "s1_base_s10400", "a_head_v2_s1", "seam2_1_nosim7800"]
S4 = ["s4_base_ref", "zero_seam2s4", "bc_seam2s4", "seam2s4", "pass4_in", "pass4_out"]


def feats(tag: str) -> np.ndarray:
    rows = []
    for p in sorted((POOL / tag).glob("*.md")):
        if len(rows) >= 400:
            break
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float)


d = json.loads(HUMAN.read_text(encoding="utf-8"))
H = np.array([r["x"] for r in d["human"]], float)
mu_h, sd_h = H.mean(0), H.std(0, ddof=1)
sd_h[sd_h == 0] = 1.0


def shift(X: np.ndarray) -> np.ndarray:
    return (X.mean(0) - mu_h) / sd_h


def cosine(u, v) -> float:
    return float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-12))


CACHE = {}


def get(tag):
    if tag not in CACHE:
        CACHE[tag] = feats(tag)
    return CACHE[tag]


print("=== 噪声底：同批随机半拆 cos（每批 100 次）===")
rng = np.random.default_rng(SEED)
noise = {}
for tag in ["seam2_1", "s4_base_ref", "zero_seam2s4"]:
    X = get(tag)
    if len(X) < 20:
        continue
    vals = []
    for _ in range(100):
        i = rng.permutation(len(X))
        vals.append(cosine(shift(X[i[: len(X) // 2]]), shift(X[i[len(X) // 2 :]])))
    noise[tag] = {"mean": round(float(np.mean(vals)), 3), "p10": round(float(np.percentile(vals, 10)), 3)}
    print("  %-16s n=%3d  cos 均值 %.3f  P10 %.3f" % (tag, len(X), noise[tag]["mean"], noise[tag]["p10"]))


def pairwise(name: str, tags: list[str]) -> dict:
    print("\n=== %s：同场景不同配方 ===" % name)
    tags = [t for t in tags if (POOL / t).exists() and len(get(t)) >= 20]
    vecs = {t: shift(get(t)) for t in tags}
    print("%-22s %4s" % ("批次", "n"))
    for t in tags:
        print("%-22s %4d" % (t, len(get(t))))
    vals = []
    print("\n余弦矩阵：")
    print("%-22s" % "" + "".join("%9s" % t[:8] for t in tags))
    for a in tags:
        line = ""
        for b in tags:
            c = cosine(vecs[a], vecs[b])
            if a != b:
                vals.append(c)
            line += "%9.2f" % c
        print("%-22s" % a[:22] + line)
    med = round(float(np.median(vals)), 3)
    print("\n两两 cos：中位 %.3f  最小 %.3f  最大 %.3f  （%d 对）" % (med, min(vals), max(vals), len(vals)))
    return {"batches": {t: int(len(get(t))) for t in tags}, "median": med,
            "min": round(min(vals), 3), "max": round(max(vals), 3), "n_pairs": len(vals)}


r1 = pairwise("场景 1", S1)
r4 = pairwise("场景 4", S4)
cross = cosine(shift(get("seam2_1")), shift(get("s4_base_ref")))
print("\n跨场景（seam2_1 vs s4_base_ref）cos = %+.3f" % cross)

c1 = r1["median"] >= 0.70
c1p = r1["median"] < 0.30
c2 = min(v["mean"] for v in noise.values()) >= 0.85
c3 = r4["median"] >= 0.70
print("\n判据(plans/258 §三)：C1 场景1内中位cos>=0.70=%s(%.3f) | C1' <0.30=%s | C2 噪声底>=0.85=%s | C3 场景4内>=0.70=%s(%.3f)"
      % (c1, r1["median"], c1p, c2, c3, r4["median"]))

OUT.write_text(json.dumps({"axes": AX, "noise": noise, "scene1": r1, "scene4": r4,
                           "cross_s1_s4": round(cross, 3),
                           "criteria": {"C1_s1_stable": bool(c1), "C1p_s1_unstable": bool(c1p),
                                        "C2_noise_floor_ok": bool(c2), "C3_s4_stable": bool(c3)}},
                          ensure_ascii=False, indent=1), encoding="utf-8")
print("\n已写 %s" % OUT.name)
