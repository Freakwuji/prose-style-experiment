"""P9：距离/余弦能不能当 AUC 的廉价替代品（`plans/260`）。纯本地，0 次生成调用。

若某个距离标量与 AUC 的秩相关足够高，验收就不用跑 200 次半拆。
n=6，只能出提示性证据（`plans/260 §四`）。
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

import band_twoside as B  # noqa: E402

HUMAN = ROOT / "results" / "qq_human_vs_gen2.json"
POOL = ROOT / "results" / "pool_n19"
SIX = ROOT / "results" / "qq_six_arms.json"
OUT = ROOT / "results" / "qq_distance_vs_auc.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]

ARMS = {"baseline": "seam2_1", "nosim": "seam2_1_nosim", "nosim7800": "seam2_1_nosim7800",
        "sim12": "seam2_1_sim12", "tight": "seam2_1_tight", "c2fill": "seam2_1_c2fill"}


def spearman(x, y) -> float:
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    rx -= rx.mean()
    ry -= ry.mean()
    return float(rx @ ry / (np.linalg.norm(rx) * np.linalg.norm(ry) + 1e-12))


def perm_p(x, y, obs: float) -> float:
    n = len(x)
    hits = 0
    tot = 0
    for perm in itertools.permutations(range(n)):
        tot += 1
        if spearman(x, [y[i] for i in perm]) >= obs - 1e-12:
            hits += 1
    return hits / tot


def main() -> int:
    d = json.loads(HUMAN.read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)
    sd[sd == 0] = 1.0
    cov = np.cov(H.T)
    inv = np.linalg.pinv(cov)
    six = json.loads(SIX.read_text(encoding="utf-8"))["arms"]

    # 人类对参照方向（何夕 → 王晋康）
    byw = {}
    for r in d["human"]:
        byw.setdefault(r["w"].split("/")[0], []).append(r["x"])
    dref = np.array(byw["王晋康"], float).mean(0) - np.array(byw["何夕"], float).mean(0)

    rows = []
    print("%-10s %6s %7s %7s %8s" % ("arm", "n", "|d|", "maha", "cos_h"))
    for arm, tag in ARMS.items():
        fs = sorted((POOL / tag).glob("*.md"))
        if not fs:
            print("  缺少批次 %s" % tag)
            continue
        M = np.array([[float(B.feat(p.read_text(encoding="utf-8-sig"))[k]) for k in AX] for p in fs], float)
        dv = (M.mean(0) - mu) / sd
        l2 = float(np.linalg.norm(dv))
        maha = float(np.sqrt(max(dv @ inv @ dv, 0.0)))
        cosh = float(dv @ dref / (np.linalg.norm(dv) * np.linalg.norm(dref) + 1e-12))
        auc = six.get(arm, {}).get("auc_all")
        if auc is None:
            continue
        rows.append({"arm": arm, "n": len(fs), "l2": round(l2, 3), "maha": round(maha, 3),
                     "cos_h": round(cosh, 3), "auc": auc})
        print("%-10s %6d %7.3f %7.3f %+8.3f   auc=%s" % (arm, len(fs), l2, maha, cosh, auc))

    aucs = [r["auc"] for r in rows]
    out = {}
    print("\n与 AUC 的秩相关（n=%d）：" % len(rows))
    for key in ("l2", "maha", "cos_h"):
        vals = [r[key] for r in rows]
        rho = spearman(vals, aucs)
        p = perm_p(vals, aucs, rho)
        out[key] = {"spearman": round(rho, 3), "perm_p": round(p, 3)}
        print("  %-6s rho %+.3f  p=%.3f" % (key, rho, p))

    c1 = any(v["spearman"] >= 0.70 and v["perm_p"] < 0.10 for v in out.values())
    c2 = all(v["spearman"] <= 0.30 for v in out.values())
    c3 = out["l2"]["spearman"] >= 0.70
    print("\n判据(plans/260 §三)：C1 某个>=0.70且p<0.10=%s | C2 全部<=0.30=%s | C3 |d|>=0.70=%s" % (c1, c2, c3))
    if c2:
        print("  ⇒ 距离类不能替代 AUC，验收只能跑 AUC。")
    elif c1:
        print("  ⇒ 有距离可作廉价替代（但 n=6，仅为提示性证据）。")

    OUT.write_text(json.dumps({"axes": AX, "rows": rows, "corr": out,
                               "criteria": {"C1_some_usable": bool(c1), "C2_all_useless": bool(c2),
                                            "C3_l2_usable": bool(c3)}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
