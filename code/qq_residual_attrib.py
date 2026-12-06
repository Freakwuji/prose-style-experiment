"""P130：nosim 之后的残余宽度归因（理想上界法，承 `plans/420`）。

对 `seam2_1_nosim`（60 窗）与基线 `seam2_1`：逐轴把方差清零（Z 轴置 0）后重算色散，
枚举 size≤3 的轴子集，找**使 S 降到带内（n=40 带 4.076）的最小轴集**。
⚠️ 这是**理想上界**：真实筛选拿不到这个效果（`plans/421` 只挽回 1/3），只用于归因。零 LLM。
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

POOL = ROOT / "results" / "pool_n19"
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_residual_attrib.json"
BAND = 4.076          # n=40 的人类带上界（plans/429）
N = 40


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

    res = {"band": BAND, "n": N, "pools": {}}
    for tag in ("seam2_1_nosim", "seam2_1"):
        fs = sorted((POOL / tag).glob("s1c*.md"))[:N]
        if len(fs) < N:
            print("%s 窗不足" % tag)
            continue
        v = []
        for p in fs:
            ft = B.feat(read(p))
            v.append([ft[k] for k in AX7])
        Z0 = (np.array(v, float) - mu) / sd
        base = disp(Z0)
        means = np.array([float(np.mean([ft])) for ft in []]) if False else None
        print("\n=== %s（n=%d）S = %.3f（带 %.3f，超出 %+.3f）===" % (tag, N, base, BAND, base - BAND))
        single = {}
        for i, ax in enumerate(AX7):
            Z = Z0.copy(); Z[:, i] = 0.0
            s = disp(Z); single[ax] = s
        for ax, s in sorted(single.items(), key=lambda kv: kv[1]):
            print("  清零 %-4s ⇒ S %.3f（降 %.3f）%s" % (ax, s, base - s, "✅进带" if s <= BAND else ""))

        best = None
        for k in (1, 2, 3):
            for comb in itertools.combinations(AX7, k):
                Z = Z0.copy()
                for ax in comb:
                    Z[:, AX7.index(ax)] = 0.0
                s = disp(Z)
                if s <= BAND:
                    if best is None or k < best[0]:
                        best = (k, comb, s)
            if best:
                break
        if best:
            print("  ⇒ 最小进带轴集（size=%d）：%s ⇒ S %.3f" % (best[0], "+".join(best[1]), best[2]))
        else:
            Z = Z0.copy(); Z[:] = 0.0
            print("  ⇒ 七轴全清零 S = 0.000（无条件进带）；size≤3 无解")
        res["pools"][tag] = {"S": round(base, 3), "single": {k: round(v, 3) for k, v in single.items()},
                             "min_set": list(best[1]) if best else None,
                             "min_set_S": round(best[2], 3) if best else None}

    a = res["pools"].get("seam2_1", {}).get("single", {})
    b = res["pools"].get("seam2_1_nosim", {}).get("single", {})
    if a and b:
        print("\n=== 两池的『清零收益』对比（基线 vs nosim）===")
        print("  轴   基线降幅  nosim降幅")
        for ax in AX7:
            print("  %-4s %8.3f %9.3f" % (ax, a[ax] and res["pools"]["seam2_1"]["S"] - a[ax],
                                          res["pools"]["seam2_1_nosim"]["S"] - b[ax]))
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
