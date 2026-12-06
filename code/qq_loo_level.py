"""P132：留一轴控制（去掉构造性相关）。

`plans/431` 的相关是「轴均值 j」对「色散（由含 j 的七轴算出）」算的，存在构造性相关。
本实验对每根轴 j：用**不含 j 的六轴**重算色散 S_{-j}，再与 j 的均值相关。
若仍相关 ⇒ j 的水平预测"别的轴的离散程度"，不是同源artifact。零 LLM。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
FEATS = [ROOT / "results" / "qq_pool_sweep_feats.json",
         ROOT / "results" / "qq_disp_screen_feats.json",
         ROOT / "results" / "qq_relax_feats.json",
         ROOT / "results" / "qq_axis_robustness_feats.json",
         ROOT / "results" / "qq_arrange_feats.json"]
TEN = ROOT / "results" / "qq_axis_tension.json"
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_loo_level.json"


def disp(Z):
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    return float(D[iu].mean())


def main() -> int:
    hum = json.loads(WINF.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    cache: dict[str, list] = {}
    for p in FEATS:
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for k, v in d.items():
            if "|" in k and isinstance(v, list) and len(v) == 7:
                cache.setdefault(k, v)
    s7 = {r["tag"]: r["S7"] for r in json.loads(TEN.read_text(encoding="utf-8"))["rows"]}

    tags, mats = [], []
    for tag in sorted(s7):
        keys = [k for k in cache if k.startswith(tag + "|")]
        if len(keys) < 15:
            continue
        tags.append(tag)
        mats.append(np.array([cache[k] for k in keys], float))
    n = len(tags)
    print("池 %d" % n)
    if n < 15:
        print("样本不足")
        return 1

    means = np.array([m.mean(0) for m in mats])          # n × 7
    Sfull = np.array([disp((m - mu) / sd) for m in mats])
    print("全七轴色散均值 %.3f" % Sfull.mean())

    print("\n留一轴控制（S 用其余六轴重算；r 仍含构造性的是『全七轴』那列）")
    print("  轴    r(全七轴)  r(留一后六轴)   大幅衰减?")
    out = {}
    for j, ax in enumerate(AX7):
        rest = [i for i in range(7) if i != j]
        Sloo = np.array([disp(((m[:, rest] - mu[rest]) / sd[rest])) for m in mats])
        rf = float(np.corrcoef(means[:, j], Sfull)[0, 1])
        rl = float(np.corrcoef(means[:, j], Sloo)[0, 1])
        drop = abs(rf) - abs(rl)
        out[ax] = {"r_full": round(rf, 3), "r_loo": round(rl, 3), "drop": round(drop, 3)}
        print("  %-4s %+10.3f %+12.3f %10s" % (ax, rf, rl, "❗衰减%.2f" % drop if drop > 0.25 else ""))

    print("\n=== 判定 ===")
    keep = [a for a in AX7 if abs(out[a]["r_loo"]) >= 0.40 and out[a]["drop"] <= 0.25]
    shr = [a for a in AX7 if out[a]["drop"] > 0.25]
    if keep:
        print("  留一后仍稳（|r|≥0.40 且衰减≤0.25）：%s ⇒ 这些轴的水平预测**别的轴**的离散程度，非构造 artifact"
              % keep)
    if shr:
        print("  ❗因构造性相关而大幅衰减：%s ⇒ 该轴的『水平-色散』相关主要来自同源特征" % shr)
    if not keep:
        print("  ❗无轴通过留一控制 ⇒ `plans/431` 的相关可能主要是构造性的，需要下调其地位")
    out["_keep"] = keep
    out["_shrunk"] = shr
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
