"""P11：`a_p8_n2_high` 的 AUC 0.670 是真偏近还是小样本偏差（`plans/262`）。纯本地。

三个数：
  1. 自拟合 AUC（惯用口径，内部自己半拆方向）
  2. 外部方向 AUC（方向在「人类子样本 + seam2_1」上拟合，再检验本批）
  3. n 匹配零分布（从 seam2_1 抽 40 份，重复 100 次）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402
from qq_scene_transfer import half_auc_same  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_small_n_check.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
REPS = 200
NREP = 100
SEED = 2026


def feats(tag: str, scene: int | None = None, limit: int | None = None) -> np.ndarray:
    fs = sorted((POOL / tag).glob("*.md"))
    if scene is not None:
        fs = [p for p in fs if p.name.startswith("s%dc" % scene)]
    if limit:
        fs = fs[:limit]
    rows = []
    for p in fs:
        f = B.feat(p.read_text(encoding="utf-8-sig"))
        rows.append([float(f[k]) for k in AX])
    return np.array(rows, float)


def lda_dir(A: np.ndarray, Bm: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mu = np.vstack([A, Bm]).mean(0)
    sd = np.vstack([A, Bm]).std(0, ddof=1)
    sd[sd == 0] = 1.0
    A, Bm = (A - mu) / sd, (Bm - mu) / sd
    C = np.cov(np.vstack([A, Bm]).T)
    inv = np.linalg.pinv(C)
    w = inv @ (Bm.mean(0) - A.mean(0))
    return w, mu, sd


def auc_of(pos: np.ndarray, neg: np.ndarray) -> float:
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    s = np.concatenate([pos, neg])
    r = np.argsort(np.argsort(s)) + 1
    n1, n0 = len(pos), len(neg)
    return float((r[:n1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def external_auc(H: np.ndarray, S1: np.ndarray, target: np.ndarray, rng, reps: int = REPS) -> float:
    """方向在「人类子样本 + seam2_1」上拟合，在「人类另一半 vs target」上检验。"""
    n = len(S1)
    vals = []
    for _ in range(reps):
        hi = rng.permutation(len(H))
        A, B = H[hi[:n]], H[hi[n:2 * n]]
        w, mu, sd = lda_dir(A, S1)
        p = (B - mu) / sd @ w      # 人类半边
        q = (target - mu) / sd @ w  # 目标批
        # w 指向"机器端"（Bm.mean - A.mean），故 AUC 应为 P(目标 > 人类)，不能反着写
        vals.append(auc_of(q, p))
    return float(np.mean(vals))


def main() -> int:
    rng = np.random.default_rng(SEED)
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu_h, sd_h = H.mean(0), H.std(0, ddof=1)
    S1 = feats("seam2_1")

    print("=== n 匹配零分布：从 seam2_1(200) 抽 40 份，重复 %d 次 ===" % NREP)
    null = []
    for _ in range(NREP):
        idx = rng.permutation(len(S1))[:40]
        null.append(half_auc_same(H, S1[idx], REPS))
    null = np.array(null)
    nm, ns = float(null.mean()), float(null.std(ddof=1))
    print("  零分布 AUC：均值 %.3f  SD %.3f  P5 %.3f  P95 %.3f" % (nm, ns, *np.percentile(null, [5, 95])))

    arms = ["a_p8_n2_high", "a_p8_n1_high", "a_p8_ninf_low"]
    rows = []
    print("\n=== 各批（n≈40，场景 1）===")
    print("%-16s %4s %7s %9s %9s" % ("批次", "n", "|d|", "自拟合AUC", "外部方向AUC"))
    for tag in arms:
        M = feats(tag, scene=1)
        l2 = float(np.linalg.norm((M.mean(0) - mu_h) / sd_h))
        a_self = half_auc_same(H, M, REPS)
        a_ext = external_auc(H, S1, M, rng)
        rows.append({"tag": tag, "n": len(M), "l2": round(l2, 3),
                     "auc_self": round(a_self, 3), "auc_external": round(a_ext, 3)})
        print("%-16s %4d %7.3f %9.3f %9.3f" % (tag, len(M), l2, a_self, a_ext))

    ref = next(r for r in rows if r["tag"] == "a_p8_n2_high")
    c1 = 0.80 <= nm <= 0.84 and ns <= 0.05
    c2 = ref["auc_self"] < nm - 3 * ns
    c3 = ref["auc_external"] < 0.75
    print("\n判据(plans/262 §四)：")
    print("  C1 n=40零分布均值在0.80-0.84且SD<=0.05 = %s (%.3f, %.3f)" % (c1, nm, ns))
    print("  C2 自拟合AUC < 均值-3SD = %s (%.3f vs 阈值%.3f)" % (c2, ref["auc_self"], nm - 3 * ns))
    print("  C3 外部方向AUC < 0.75 = %s (%.3f)" % (c3, ref["auc_external"]))
    if not c1:
        print("  ⇒ 小样本本身有偏差，40 份的 AUC 不能与 200 份直接比较。")
    elif c2 and c3:
        print("  ⇒ 0.670 不是小样本或方向来源的产物，该批确实更接近人类。")
    else:
        print("  ⇒ 至少一个解释未被排除，结论保持不确定。")

    per = {}
    for tag in arms + ["seam2_1"]:
        M = feats(tag, None) if tag == "seam2_1" else feats(tag, scene=1)
        per[tag] = {k: round(float(v), 3) for k, v in zip(AX, (M.mean(0) - mu_h) / sd_h)}
    print("\n逐轴偏移：")
    print("%-16s " % "" + " ".join("%6s" % k for k in AX))
    for tag, sh in per.items():
        print("%-16s " % tag + " ".join("%+6.2f" % sh[k] for k in AX))

    OUT.write_text(json.dumps({"null_40": {"mean": round(nm, 3), "sd": round(ns, 3),
                                           "p5": round(float(np.percentile(null, 5)), 3),
                                           "p95": round(float(np.percentile(null, 95)), 3),
                                           "nrep": NREP},
                               "rows": rows, "shifts": per,
                               "criteria": {"C1_null_ok": bool(c1), "C2_beyond_3sd": bool(c2),
                                            "C3_external_dir": bool(c3)}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
