"""P47：O3 与 O3c 的跨臂镜像检验（`plans/299`）。纯本地，0 次生成。"""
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
OUT = ROOT / "results" / "qq_o3_mirror.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
MIN_N = 100
SAMPLE = 60      # 每批最多抽 60 篇（B.feat 很慢；抽样已足以估计批均值）
SEED = 47

# 只取本线自己产出的、有明确配方记录的批（避免 130 批全量计算）
KEEP_PREFIX = ("s1_", "s2_", "p_", "ch_base", "ch_lean6", "c_base", "c_lean6",
               "c_nobare", "seam2_1", "s4_base_ref", "b_conn", "b_long2")


def numkey(p: Path) -> int:
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def rho(x, y) -> float:
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    return float((rx - rx.mean()) @ (ry - ry.mean()) /
                 (np.linalg.norm(rx - rx.mean()) * np.linalg.norm(ry - ry.mean()) + 1e-12))


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    arms = []
    rng = np.random.default_rng(SEED)
    for sub in sorted(POOL.iterdir()):
        if not sub.is_dir() or not sub.name.startswith(KEEP_PREFIX):
            continue
        fs = sorted(sub.glob("*.md"), key=numkey)
        if len(fs) < MIN_N:
            continue
        if len(fs) > SAMPLE:
            pick = sorted(rng.choice(len(fs), SAMPLE, replace=False))
            fs = [fs[i] for i in pick]
        M = np.array([[float(B.feat(p.read_text(encoding="utf-8-sig"))[k]) for k in AX]
                      for p in fs], float)
        z = (M.mean(0) - mu) / sd
        arms.append({"tag": sub.name, "n": len(fs), "l2": float(np.linalg.norm(z)),
                     "z_O3c": float(z[0]), "z_O3": float(z[1]), "z": z.tolist()})
    print("批数 = %d（每批 >=%d 篇）" % (len(arms), MIN_N))
    o3c = np.array([a["z_O3c"] for a in arms])
    o3 = np.array([a["z_O3"] for a in arms])
    l2 = np.array([a["l2"] for a in arms])
    print("\nSpearman rho(z_O3c, z_O3) = %+.3f" % rho(o3c, o3))
    print("Pearson  r(z_O3c, z_O3)   = %+.3f" % float(np.corrcoef(o3c, o3)[0, 1]))
    print("Spearman rho(z_O3, |d|)   = %+.3f" % rho(o3, l2))
    print("Spearman rho(z_O3c, |d|)  = %+.3f" % rho(o3c, l2))
    print("\nz_O3:  均值 %+.2f  SD %.2f  min %+.2f  max %+.2f" % (o3.mean(), o3.std(ddof=1), o3.min(), o3.max()))
    print("z_O3c: 均值 %+.2f  SD %.2f  min %+.2f  max %+.2f" % (o3c.mean(), o3c.std(ddof=1), o3c.min(), o3c.max()))
    le0 = [a for a in arms if a["z_O3"] <= 0]
    print("\nz_O3 <= 0 的批：%d / %d" % (len(le0), len(arms)))
    for a in sorted(arms, key=lambda x: x["z_O3"])[:6]:
        print("   最靠人类侧: %-26s z_O3=%+.2f  z_O3c=%+.2f  |d|=%.3f  n=%d"
              % (a["tag"], a["z_O3"], a["z_O3c"], a["l2"], a["n"]))
    best = min(arms, key=lambda x: x["l2"])
    print("   |d| 最小的批: %-24s z_O3=%+.2f z_O3c=%+.2f |d|=%.3f" % (best["tag"], best["z_O3"], best["z_O3c"], best["l2"]))
    r = rho(o3c, o3)
    v1, v2, v3 = r <= -0.85, r >= -0.55, len(le0) == 0
    print("\n判据(plans/299 §三)：V1 冗余(<=-0.85)=%s | V2 独立(>=-0.55)=%s | V3 未触及(z_O3<=0的批=0)=%s"
          % (v1, v2, v3))
    OUT.write_text(json.dumps({"n_arms": len(arms), "rho": r,
                               "pearson": float(np.corrcoef(o3c, o3)[0, 1]),
                               "rho_o3_l2": rho(o3, l2), "rho_o3c_l2": rho(o3c, l2),
                               "o3_mean": float(o3.mean()), "o3_min": float(o3.min()),
                               "o3c_mean": float(o3c.mean()),
                               "n_le0": len(le0), "arms": arms,
                               "criteria": {"V1": bool(v1), "V2": bool(v2), "V3": bool(v3)}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
