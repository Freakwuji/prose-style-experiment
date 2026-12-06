"""P143：nosim 配对 ΔS7 的自助法置信区间（窗级重采样）。

对每一对：pool 内分别重采样 lean6 与 +nosim 的窗（各 n=17），重算 ΔS7，给 2.5–97.5 分位。
零 LLM。用于判断"三对全为正"里哪些显著异于 0。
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
PAIRS = [("A(93001)", "p140_L6c", "p128_C"),
         ("B(96001)", "p140_L6a", "p138_Cn"),
         ("C(99201)", "p140_L6b", "p139_Cn"),
         ("D(101201)", "p141_L6d", "p141_Nd")]
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_nosim_ab_ci.json"
N = 17
NBOOT = 2000


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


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

    def Z(tag):
        fs = sorted((POOL / tag).glob("s1c*.md"))[:N]
        V = []
        for p in fs:
            ft = B.feat(read(p))
            V.append([ft[k] for k in AX7])
        return (np.array(V, float) - mu) / sd

    rng = np.random.default_rng(4242)
    out = {"n": N, "boot": NBOOT, "pairs": {}}
    print("n=%d，参与自助的窗数 %d 对，NBOOT=%d" % (N, len(PAIRS), NBOOT))
    print("\n配对        ΔS7 点估计   95% CI              含 0？")
    for name, ln, nn in PAIRS:
        Za, Zb = Z(ln), Z(nn)
        point = disp(Zb) - disp(Za)
        bs = np.empty(NBOOT)
        for i in range(NBOOT):
            ia = rng.integers(0, len(Za), len(Za))
            ib = rng.integers(0, len(Zb), len(Zb))
            bs[i] = disp(Zb[ib]) - disp(Za[ia])
        lo, hi = np.percentile(bs, [2.5, 97.5])
        has0 = lo <= 0 <= hi
        out["pairs"][name] = {"d7": round(float(point), 3),
                              "ci": [round(float(lo), 3), round(float(hi), 3)],
                              "includes_zero": bool(has0)}
        print("  %-9s %+8.3f   [%+.3f, %+.3f]   %s"
              % (name, point, lo, hi, "是（不显著）" if has0 else "否 ⇒ 显著为正"))

    nz = [k for k, v in out["pairs"].items() if not v["includes_zero"]]
    allpos = all(v["d7"] > 0 for v in out["pairs"].values())
    out["summary"] = ("三对全正，%d 对的 95%%CI 排除 0（%s）" % (len(nz), nz)) if allpos else "有待复核"
    print("\n==> " + out["summary"])
    if len(nz) >= 2 and allpos:
        print("   ⇒ 重新排序后仍是同一结论：**nosim 不降反升**，不是抽样偶然")
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


