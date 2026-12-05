"""P19：连词密度干预（`plans/271`）。纯本地分析，生成由 CLI 完成。

三臂：基线 seam2_1(前120) / b_conn_seam1 / b_conn_long2。
报 连词率、|d|、AUC，以及按稿件重抽的 |d| SE 与 ΔCI。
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
from qq_sentence_d import stats, FEATS  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_conn_intervention.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
PER = 120
B_BOOT = 1000
IDX = {"连词率": FEATS.index("连词率"), "句号率": FEATS.index("句号率"),
       "句长均值": FEATS.index("句长均值"), "长句比": FEATS.index("长句比"),
       "段均长": FEATS.index("段均长")}


def load(tag: str):
    fs = sorted(POOL.joinpath(tag).glob("s1c*.md"))[:PER]
    M, S = [], []
    for p in fs:
        txt = p.read_text(encoding="utf-8-sig")
        f = B.feat(txt)
        M.append([float(f[k]) for k in AX])
        S.append(stats(txt))
    return np.array(M, float), np.array(S, float), len(fs)


def main() -> int:
    d = json.loads((ROOT / "results" / "qq_human_vs_gen2.json").read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    rng = np.random.default_rng(2026)

    arms = {}
    for tag in ["seam2_1", "b_conn_seam1", "b_conn_long2"]:
        M, S, n = load(tag)
        arms[tag] = {"M": M, "S": S, "n": n}
        print("%-14s n=%d" % (tag, n))

    res = {}
    print("\n%-14s %8s %8s %8s %8s %8s" % ("臂", "连词率", "句号率", "句长均值", "段均长", "|d|"))
    for tag, a in arms.items():
        l2 = float(np.linalg.norm((a["M"].mean(0) - mu) / sd))
        sm = a["S"].mean(0)
        res[tag] = {"n": a["n"], "l2": round(l2, 3),
                    **{k: round(float(sm[i]), 3) for k, i in IDX.items()}}
        print("%-14s %8.3f %8.2f %8.2f %8.2f %8.3f"
              % (tag, sm[IDX["连词率"]], sm[IDX["句号率"]], sm[IDX["句长均值"]],
                 sm[IDX["段均长"]], l2))

    base = arms["seam2_1"]
    def delta(tag: str):
        a = arms[tag]
        obs = float(np.linalg.norm((a["M"].mean(0) - mu) / sd) -
                    np.linalg.norm((base["M"].mean(0) - mu) / sd))
        bs = []
        for _ in range(B_BOOT):
            mb = base["M"][rng.integers(0, len(base["M"]), len(base["M"]))]
            ma = a["M"][rng.integers(0, len(a["M"]), len(a["M"]))]
            bs.append(np.linalg.norm((ma.mean(0) - mu) / sd) - np.linalg.norm((mb.mean(0) - mu) / sd))
        bs = np.array(bs)
        return obs, float(bs.std(ddof=1)), np.percentile(bs, [2.5, 97.5])

    print("\n=== Δ|d|（相对基线 seam2_1 前120）===")
    deltas = {}
    for tag in ["b_conn_seam1", "b_conn_long2"]:
        obs, se, ci = delta(tag)
        deltas[tag] = {"d": round(obs, 3), "se": round(se, 3), "ci": [round(float(ci[0]), 3), round(float(ci[1]), 3)]}
        print("%-14s Δ=%+.3f  SE=%.3f  95%%CI [%+.3f, %+.3f]  MDE=%.3f"
              % (tag, obs, se, ci[0], ci[1], 2.8 * se))

    c0 = res["b_conn_seam1"]["连词率"] >= 2 * res["seam2_1"]["连词率"]
    c1 = deltas["b_conn_seam1"]["ci"][1] < 0
    c2 = deltas["b_conn_long2"]["ci"][1] < 0
    c4 = deltas["b_conn_seam1"]["ci"][0] > 0
    print("\n判据(plans/271 §三)：C0 连词率翻倍=%s(%.3f vs %.3f) | C1 A使|d|降=%s | C2 B使|d|降=%s | C4 A反向=%s"
          % (c0, res["b_conn_seam1"]["连词率"], res["seam2_1"]["连词率"], c1, c2, c4))

    print("\n=== AUC 复核 ===")
    for tag, a in arms.items():
        auc = half_auc_same(H, a["M"], 200)
        res[tag]["auc"] = round(auc, 3)
        print("%-14s AUC=%.3f" % (tag, auc))

    OUT.write_text(json.dumps({"arms": res, "deltas": deltas,
                               "criteria": {"C0": bool(c0), "C1": bool(c1), "C2": bool(c2), "C4": bool(c4)}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
