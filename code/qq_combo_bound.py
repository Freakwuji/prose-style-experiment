"""P134：两杠杆的现有上限与「组合」的反事实上界。

1) 现有单杠杆上限：C 最低池、C2 最高池的 S7；
2) 反事实：把 `seam2_1_nosim` 的 C2 列换成 `p68_conn1_200`（C2=168.6）的 C2 分布后重算 S7，
   看"若同时做到压 C + 提 C2"的理想效果。**不可实现，只作上界。** 零 LLM。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_combo_bound.json"
BAND = 4.038
DRAWS = 20


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def feats(tag: str, n: int = 40):
    fs = sorted((POOL / tag).glob("s1c*.md"))[:n]
    v = []
    for p in fs:
        ft = B.feat(read(p))
        v.append([ft[k] for k in AX7])
    return np.array(v, float)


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
    J = AX7.index("C2")

    A = feats("seam2_1_nosim")
    D2 = feats("p68_conn1_200")
    print("seam2_1_nosim: n=%d  C=%.2f C2=%.1f" % (len(A), A[:, 4].mean(), A[:, J].mean()))
    print("p68_conn1_200: n=%d  C=%.2f C2=%.1f" % (len(D2), D2[:, 4].mean(), D2[:, J].mean()))
    sA = disp((A - mu) / sd)
    print("\n现状 S7 = %.3f（带 %.3f，超出 %+.3f）" % (sA, BAND, sA - BAND))

    # 反事实：把 A 的 C2 列替换为 D2 的 C2 分布（随机分配，重复取均值）
    rng = np.random.default_rng(20261207)
    vals = []
    for _ in range(DRAWS):
        Ac = A.copy()
        Ac[:, J] = rng.choice(D2[:, J], size=len(A), replace=True)
        vals.append(disp((Ac - mu) / sd))
    print("\n反事实（C 保持 nosim 水平、C2 提到 p68_conn1 水平）：S7 = %.3f ± %.3f"
          % (float(np.mean(vals)), float(np.std(vals))))
    print("  ⇒ 距带 %+.3f" % (float(np.mean(vals)) - BAND))

    # 再进一步：C2 提到 p_base_150 的水平（200.2）
    B2 = feats("p_base_150")
    vals2 = []
    for _ in range(DRAWS):
        Ac = A.copy()
        Ac[:, J] = rng.choice(B2[:, J], size=len(A), replace=True)
        vals2.append(disp((Ac - mu) / sd))
    print("反事实（C2 提到 p_base_150 的 200.2）：S7 = %.3f ± %.3f ⇒ 距带 %+.3f"
          % (float(np.mean(vals2)), float(np.std(vals2)), float(np.mean(vals2)) - BAND))

    res = {"band": BAND, "now": round(sA, 3),
           "counterfactual_c2_168": round(float(np.mean(vals)), 3),
           "counterfactual_c2_200": round(float(np.mean(vals2)), 3),
           "note": "把 C2 列替换为另一池的分布是反事实，不可实现，只作上界"}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
