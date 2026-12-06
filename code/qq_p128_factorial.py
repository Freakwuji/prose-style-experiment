"""P128 因子分析（预注册 `plans/427`）：2×2 × 两套轴，n 固定取最小单元规模。

试点口径：n = min(各单元文件数, 15)；人类带在同 n 下重算（7 轴 1000 字窗、13 轴 700 字窗）。零 LLM。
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
CELLS = ["p128_A", "p128_B", "p128_C", "p128_D"]
DESC = {"p128_A": "lean6", "p128_B": "lean6+c2fill", "p128_C": "lean6+nosim",
        "p128_D": "lean6+c2fill+nosim"}
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_p128_factorial.json"
DRAWS = 5
BAND7_REF, BAND13_LO, BAND13_HI = 4.038, 4.589, 4.824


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


def human13(rng, n):
    """700 字人类窗 → 13 轴基准与同 n 带。"""
    HB.WIN = 700
    rows = []
    for name, specs in HB.PEERS.items():
        for spec in specs:
            if isinstance(spec, str):
                mode, _, p = spec.partition("Path('")
                mode = mode.strip("(' ,"); p = p.rstrip("')")
            else:
                mode, p = spec; p = str(p)
            p = Path(p)
            if not p.exists():
                continue
            works = HB.load_files(p) if mode == "files" else HB.load_sections(p)
            for fn, t in works:
                for r in HB.work_windows(str(fn), t, 4):
                    r["author"] = name
                    rows.append(r)
    hb = json.loads((ROOT / "results" / "h_band_windows.json").read_text(encoding="utf-8"))
    keys = [k for k in hb["windows"][0] if k not in ("author", "work", "offset")]
    bya: dict[str, list] = {}
    for r in rows:
        a = r.get("a") or {}
        if a:
            bya.setdefault(r["author"], []).append([float(a[k]) for k in keys])
    Hall = np.array([x for a in sorted(bya) for x in bya[a]], float)
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    hs = {}
    for a in sorted(bya):
        Z = (np.array(bya[a], float) - mu) / sd
        if len(Z) < n:
            continue
        hs[a] = float(np.mean([disp(Z[rng.choice(len(Z), n, False)]) for _ in range(DRAWS)]))
    return keys, mu, sd, hs


def main() -> int:
    files = {}
    for c in CELLS:
        fs = sorted((POOL / c).glob("s1c*.md"))
        files[c] = fs
        print("%-8s %-20s %d 篇" % (c, DESC[c], len(fs)))
    n = min(min(len(v) for v in files.values()), 15)
    print("\n试点 n = %d（各单元取前 n 篇，sorted 选取，无随机）" % n)

    rng = np.random.default_rng(20261207)
    # --- 7 轴 ---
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
    print("7 轴人类带 @n=%d：%s ⇒ 上界 %.3f（参照值 4.038 @n=50）"
          % (n, {k: round(v, 2) for k, v in h7.items()}, band7))

    # --- 13 轴 ---
    keys13, mu13, sd13, h13 = human13(rng, n)
    band13_hi = max(h13.values())
    band13_lo = min(h13.values())
    print("13 轴人类带 @n=%d：%s ⇒ %.3f–%.3f" % (n, {k: round(v, 2) for k, v in h13.items()},
                                            band13_lo, band13_hi))

    res = {"n": n, "band7": round(band7, 3), "band13": [round(band13_lo, 3), round(band13_hi, 3)],
           "cells": {}}
    print("\n单元  配方                    S7(纹理)   S13(排列)")
    for c in CELLS:
        fs = files[c][:n]
        v7, v13 = [], []
        for p in fs:
            t = read(p)
            ft = B.feat(t)
            v7.append([ft[k] for k in AX7])
            a = HB.axes(t)
            if a:
                v13.append([float(a[k]) for k in keys13])
        if len(v7) < n or len(v13) < n:
            print("  %s 可用窗不足（7轴 %d / 13轴 %d）" % (c, len(v7), len(v13)))
            continue
        Z7 = (np.array(v7, float) - mu7) / sd7
        Z13 = (np.array(v13, float) - mu13) / sd13
        s7 = float(np.mean([disp(Z7[rng.choice(n, n, False)]) for _ in range(DRAWS)]))
        s13 = float(np.mean([disp(Z13[rng.choice(n, n, False)]) for _ in range(DRAWS)]))
        res["cells"][c] = {"desc": DESC[c], "n": n, "S7": round(s7, 3), "S13": round(s13, 3)}
        print("  %-6s %-22s %7.3f   %7.3f" % (c, DESC[c], s7, s13))

    a = res["cells"].get("p128_A")
    if a:
        print("\n相对 A（ΔS13 正=编排放宽✓；ΔS7 负=纹理收紧✓）")
        for c in CELLS[1:]:
            v = res["cells"].get(c)
            if not v:
                continue
            d13, d7 = v["S13"] - a["S13"], v["S7"] - a["S7"]
            v["d13"], v["d7"] = round(d13, 3), round(d7, 3)
            print("  %-6s Δ13 %+.3f  Δ7 %+.3f  %s" % (c, d13, d7,
                                                      "Q2方向成立" if d13 >= 0.6 and d7 <= -0.6 else ""))
        q1 = [c for c, v in res["cells"].items() if v["S7"] <= band7 and v["S13"] >= band13_lo]
        q2 = [c for c, v in res["cells"].items() if v.get("d13", -9) >= 0.6 and v.get("d7", 9) <= -0.6]
        q4 = [c for c, v in res["cells"].items() if v.get("d13", 0) <= -0.6 or v.get("d7", 0) >= 0.6]
        verdict = ("Q1 突破：%s" % q1 if q1 else "Q2 方向成立：%s" % q2 if q2 else
                   "Q4 反向：%s" % q4 if q4 else "Q3 方向不成立（全部单元未达 Q2）")
        res["verdict"] = verdict
        print("\n==> " + verdict)
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
