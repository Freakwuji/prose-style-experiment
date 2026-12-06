"""P110：温度 0.30 vs 0.85 的色散对比（预注册 `plans/399`）。

同骨架 `state`、同配方 `charhook,holdobj,nobare,nb2,lema3,seam2`、同场景 s1、
同模型 `deepseek-flash`，**唯一差别是 TEMP**（0.85 → 0.30）。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import windows  # noqa: E402

WIN = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
CACHE = ROOT / "results" / "qq_temp_feats.json"
OUT = ROOT / "results" / "qq_temp_lever.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
N = 100
ARMS = {"t30_100": 0.30, "s1_lean6_200": 0.85}


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def main() -> int:
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack(list(H.values()))
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    t0 = time.time()
    out = {}
    for tag, temp in ARMS.items():
        files = sorted((POOL / tag).glob("s1c*.md"))[:N]
        rows = []
        for p in files:
            key = "%s|%s" % (tag, p.name)
            if key in cache:
                rows.append(cache[key]); continue
            ws = windows(read(p))
            if not ws:
                continue
            ft = B.feat(ws[0])
            row = [ft[k] for k in AX]
            cache[key] = row
            rows.append(row)
            if len(rows) % 20 == 0:
                CACHE.write_text(json.dumps(cache), encoding="utf-8")
                print("  %s %d/%d（%.0fs）" % (tag, len(rows), len(files), time.time() - t0), flush=True)
        CACHE.write_text(json.dumps(cache), encoding="utf-8")
        if len(rows) < 50:
            print("  %s 窗数 %d 不足 ⇒ 作废" % (tag, len(rows)))
            continue
        Z = (np.array(rows, float) - mu) / sd
        D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
        iu = np.triu_indices(len(Z), 1)
        S = float(D[iu].mean())
        out[tag] = {"temp": temp, "windows": len(rows), "files": len(files),
                    "yield": len(rows) / max(1, len(files)), "dispersion": S,
                    "abs_d": float(np.linalg.norm(Z.mean(0)))}
        print("  %-16s TEMP %.2f 窗 %d 色散 %.3f ｜|d| %.3f"
              % (tag, temp, len(rows), S, out[tag]["abs_d"]), flush=True)

    a = out.get("t30_100"); b = out.get("s1_lean6_200")
    print("\n人类色散带 [0.927, 4.038]")
    if a and b:
        d = a["dispersion"] - b["dispersion"]
        print("TEMP 0.30 色散 %.3f ｜ TEMP 0.85 色散 %.3f ｜ ΔS = %+.3f"
              % (a["dispersion"], b["dispersion"], d))
        if a["dispersion"] <= 4.038:
            vd = "T1 ✅ 温度把色散压进人类带 —— 第一个真正的生成杠杆"
        elif a["dispersion"] < b["dispersion"] - 0.5:
            vd = "T2 温度有方向性作用（ΔS ≤ -0.5）但不进带"
        elif a["dispersion"] >= b["dispersion"] - 0.2:
            vd = "T3 ❗ 温度对色散无效 ⇒ 机制推断有误"
        else:
            vd = "T4 ΔS 在 -0.5～-0.2 之间，按预注册不作结论"
        print("==> " + vd)
        out["_delta"] = d
        out["_verdict"] = vd
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
