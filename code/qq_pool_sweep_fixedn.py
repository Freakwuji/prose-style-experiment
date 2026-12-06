"""P113 修正：**固定 n 的色散比较**（原普查受"窗数越少色散越低"污染）。

每池对 n=50 做 5 次独立抽样，报均值与极差；标准化空间与 `plans/406` 一致。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

WIN = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
CACHE = ROOT / "results" / "qq_pool_sweep_feats.json"
OUT = ROOT / "results" / "qq_pool_sweep_fixedn.json"
NFIX, DRAWS = 50, 5


def disp(Z):
    D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
    iu = np.triu_indices(len(Z), 1)
    return float(D[iu].mean())


def main() -> int:
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack(list(H.values()))
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    bytag: dict[str, list] = {}
    for k, v in cache.items():
        bytag.setdefault(k.split("|")[0], []).append(v)
    rng = np.random.default_rng(20261207)
    rows = []
    for tag, vals in sorted(bytag.items()):
        if len(vals) < NFIX:
            continue
        Z = (np.array(vals, float) - mu) / sd
        # n=50 与全量的对照
        full = disp(Z)
        ss = []
        for _ in range(DRAWS):
            idx = rng.choice(len(Z), NFIX, False)
            ss.append(disp(Z[idx]))
        rows.append({"tag": tag, "n_all": len(Z), "S_all": round(full, 3),
                     "S50_mean": round(float(np.mean(ss)), 3),
                     "S50_min": round(float(np.min(ss)), 3),
                     "S50_max": round(float(np.max(ss)), 3)})
    rows.sort(key=lambda r: r["S50_mean"])
    print("固定 n=50 的池 %d 个（每池 %d 次抽样）\n" % (len(rows), DRAWS))
    print("%-22s %5s %7s %9s %9s" % ("池", "n", "S(全)", "S@50", "极差"))
    for r in rows:
        print("%-22s %5d %7.3f %9.3f %9.3f"
              % (r["tag"], r["n_all"], r["S_all"], r["S50_mean"], r["S50_max"] - r["S50_min"]))
    S = np.array([r["S50_mean"] for r in rows])
    print("\nS@50 分布：min %.3f / 中位 %.3f / max %.3f；人类上界 4.038"
          % (S.min(), float(np.median(S)), S.max()))
    print("≤4.038：%d / %d" % (int((S <= 4.038).sum()), len(S)))
    # n 混淆的证据：全量 S 与 n 的相关
    n_all = np.array([r["n_all"] for r in rows], float)
    s_all = np.array([r["S_all"] for r in rows], float)
    print("S(全) 与 n_all 的相关：%.3f（若强正 ⇒ 证实「窗数越少色散越低」）"
          % float(np.corrcoef(s_all, n_all)[0, 1]))
    OUT.write_text(json.dumps({"rows": rows, "human_max": 4.038,
                               "n_le": int((S <= 4.038).sum())},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
