"""P129：nosim 的档案独立复现（承接 `plans/428 §4.2`）。

档案里存在 `seam2_1`（基线）、`seam2_1_nosim`、`seam2_1_nosim7800`、`seam2_1_sim12`，
是**不同生成批次**。若 nosim 在档案里也把纹理色散压低约 1.0，则 P128 的试点结论得到独立复现。
n 固定取各池最小窗数；人类带同 n 重算。零 LLM。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
import h_band as HB  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
GROUPS = ["seam2_1", "seam2_1_nosim", "seam2_1_nosim7800", "seam2_1_sim12"]
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
HBASE13 = ROOT / "results" / "qq_arrange_human_base.json"
OUT = ROOT / "results" / "qq_nosim_check.json"
DRAWS = 5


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
    rng = np.random.default_rng(20261207)
    files = {}
    for g in GROUPS:
        fs = sorted((POOL / g).glob("s1c*.md"))
        files[g] = fs
        print("%-20s %d 篇" % (g, len(fs)))
    n = min(min(len(v) for v in files.values()), 40)
    print("\nn = %d" % n)

    # 7 轴基准
    hum = json.loads(WINF.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu7, sd7 = Hall.mean(0), Hall.std(0, ddof=1)
    h7 = {}
    for a in sorted(H):
        Z = (H[a] - mu7) / sd7
        h7[a] = float(np.mean([disp(Z[rng.choice(len(Z), n, False)]) for _ in range(DRAWS)]))
    band7 = max(h7.values())

    # 13 轴基准（700 字人类窗）
    base = json.loads(HBASE13.read_text(encoding="utf-8")) if HBASE13.exists() else None
    keys13 = base["axes"] if base else None
    if keys13 is None:
        print("缺少 13 轴基准，跳过排列轴")
        return 1
    mu13 = np.array(base["mu"]); sd13 = np.array(base["sd"])
    print("7 轴人类带 @n=%d 上界 %.3f｜13 轴基准取自 %s（n=40）" % (n, band7, HBASE13.name))

    res = {"n": n, "band7": round(band7, 3), "pools": {}}
    print("\n池                     S7(纹理)  S13(排列)   C 轴均值")
    for g in GROUPS:
        v7, v13, cs = [], [], []
        for p in files[g][:n]:
            t = read(p)
            ft = B.feat(t)
            v7.append([ft[k] for k in AX7])
            cs.append(ft["C"])
            a = HB.axes(t)
            if a:
                v13.append([float(a[k]) for k in keys13])
        if len(v7) < n:
            print("  %s 窗不足" % g)
            continue
        Z7 = (np.array(v7, float) - mu7) / sd7
        s7 = disp(Z7)
        s13 = disp((np.array(v13, float) - mu13) / sd13) if len(v13) >= n else float("nan")
        res["pools"][g] = {"n": n, "S7": round(s7, 3), "S13": round(s13, 3),
                           "C_mean": round(float(np.mean(cs)), 2)}
        print("  %-20s %7.3f  %7.3f   %5.2f" % (g, s7, s13, np.mean(cs)))

    base_s7 = res["pools"].get("seam2_1", {}).get("S7")
    print("\n相对 seam2_1：")
    ok = []
    for g in GROUPS[1:]:
        v = res["pools"].get(g)
        if not v or base_s7 is None:
            continue
        d = v["S7"] - base_s7
        res["pools"][g]["d7"] = round(d, 3)
        print("  %-20s ΔS7 %+.3f  C 轴 %.2f vs %.2f"
              % (g, d, v["C_mean"], res["pools"]["seam2_1"]["C_mean"]))
        if "nosim" in g and d <= -0.5:
            ok.append(g)
    print("\n=== 判定 ===")
    if ok:
        print("  R1 ✅ 档案里 nosim 同样压低纹理色散（%s，ΔS7 ≤ −0.5）⇒ P128 试点获得独立复现" % ok)
    else:
        print("  R2 ❗ 档案里 nosim 未压低纹理（或无可用池）⇒ P128 的 −1.086 可能是单批偶发")
    res["verdict"] = "R1" if ok else "R2"
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
