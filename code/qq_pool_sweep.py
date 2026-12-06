"""P113：全池普查（预注册 `plans/406`）——历史配置的宽度×中心网格，零 LLM 调用。

用法：python -u -X utf8 code/qq_pool_sweep.py [每池窗数=80]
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
CACHE = ROOT / "results" / "qq_pool_sweep_feats.json"
OUT = ROOT / "results" / "qq_pool_sweep.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
MIN_FILES, MIN_WIN = 60, 50


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def main(argv: list[str]) -> int:
    cap = int(argv[0]) if argv else 80
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack(list(H.values()))
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    tags = sorted([d for d in POOL.iterdir() if d.is_dir()])
    res = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    t0 = time.time()
    for d in tags:
        files = sorted(d.glob("s1c*.md"))[:cap]
        if len(files) < MIN_FILES:
            continue
        if d.name in res:
            continue
        rows = []
        for p in files:
            key = "%s|%s" % (d.name, p.name)
            if key in cache:
                rows.append(cache[key]); continue
            ws = windows(read(p))
            if not ws:
                continue
            ft = B.feat(ws[0])
            row = [ft[k] for k in AX]
            cache[key] = row
            rows.append(row)
        if len(rows) < MIN_WIN:
            res[d.name] = {"windows": len(rows), "files": len(files), "skip": "窗数不足"}
            print("  跳过 %-22s 窗 %d/%d" % (d.name, len(rows), len(files)), flush=True)
            continue
        Z = (np.array(rows, float) - mu) / sd
        D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
        iu = np.triu_indices(len(Z), 1)
        res[d.name] = {"windows": len(rows), "files": len(files),
                       "yield": round(len(rows) / len(files), 3),
                       "dispersion": round(float(D[iu].mean()), 3),
                       "abs_d": round(float(np.linalg.norm(Z.mean(0))), 3)}
        print("  %-22s 窗 %3d 产出 %.2f 色散 %.3f ｜|d| %.3f（%.0fs）"
              % (d.name, len(rows), res[d.name]["yield"], res[d.name]["dispersion"],
                 res[d.name]["abs_d"], time.time() - t0), flush=True)
        CACHE.write_text(json.dumps(cache), encoding="utf-8")
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    CACHE.write_text(json.dumps(cache), encoding="utf-8")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    ok = {k: v for k, v in res.items() if "dispersion" in v}
    print("\n普查池数 %d（跳过 %d）" % (len(ok), len(res) - len(ok)))
    if not ok:
        return 0
    items = sorted(ok.items(), key=lambda kv: kv[1]["dispersion"])
    print("\n最紧 12 个：")
    for k, v in items[:12]:
        print("  %-22s 色散 %.3f ｜|d| %.3f 窗 %d" % (k, v["dispersion"], v["abs_d"], v["windows"]))
    print("\n最松 6 个：")
    for k, v in items[-6:]:
        print("  %-22s 色散 %.3f ｜|d| %.3f 窗 %d" % (k, v["dispersion"], v["abs_d"], v["windows"]))
    S = np.array([v["dispersion"] for v in ok.values()])
    A = np.array([v["abs_d"] for v in ok.values()])
    print("\n色散分布：min %.3f / 中位 %.3f / max %.3f；人类上界 4.038"
          % (S.min(), float(np.median(S)), S.max()))
    print("≤4.038 的配置数：%d / %d" % (int((S <= 4.038).sum()), len(S)))
    both = [(k, v) for k, v in ok.items() if v["dispersion"] <= 4.038 and v["abs_d"] < 2.632]
    print("同时 S≤4.038 且 |d|<2.632 的配置：%d 个 %s" % (len(both), [k for k, _ in both][:6]))
    r = float(np.corrcoef(S, A)[0, 1]) if len(S) > 3 else float("nan")
    print("色散 vs |d| 的皮尔逊相关：%.3f" % r)
    res["_summary"] = {"pools": len(ok), "disp_min": float(S.min()),
                       "disp_median": float(np.median(S)), "disp_max": float(S.max()),
                       "n_le_human_max": int((S <= 4.038).sum()),
                       "n_both": len(both), "corr_S_d": r}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
