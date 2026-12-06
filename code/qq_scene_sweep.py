"""P114：跨场景宽度普查（预注册 `plans/408`）——每场景独立，固定 n=50，零 LLM 调用。

用法：python -u -X utf8 code/qq_scene_sweep.py [每池最多文件=200]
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
CACHE = ROOT / "results" / "qq_scene_sweep_feats.json"
OUT = ROOT / "results" / "qq_scene_sweep.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
MIN_FILES, MIN_WIN, NFIX, DRAWS = 60, 50, 50, 5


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


def main(argv: list[str]) -> int:
    cap = int(argv[0]) if argv else 200
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack(list(H.values()))
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    res = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    rng = np.random.default_rng(20261207)
    t0 = time.time()
    for scene in (2, 3, 4, 5):
        pre = "s%dc" % scene
        for d in sorted([x for x in POOL.iterdir() if x.is_dir()]):
            files = sorted(d.glob(pre + "*.md"))[:cap]
            if len(files) < MIN_FILES:
                continue
            key0 = "s%d|%s" % (scene, d.name)
            if key0 in res:
                continue
            rows = []
            for p in files:
                ck = "s%d|%s|%s" % (scene, d.name, p.name)
                if ck in cache:
                    rows.append(cache[ck]); continue
                ws = windows(read(p))
                if not ws:
                    continue
                ft = B.feat(ws[0])
                row = [ft[k] for k in AX]
                cache[ck] = row
                rows.append(row)
            if len(rows) < MIN_WIN:
                continue
            Z = (np.array(rows, float) - mu) / sd
            ss = [disp(Z[rng.choice(len(Z), NFIX, False)]) for _ in range(DRAWS)]
            res[key0] = {"scene": scene, "tag": d.name, "windows": len(rows),
                         "files": len(files), "yield": round(len(rows) / len(files), 3),
                         "S50": round(float(np.mean(ss)), 3),
                         "S50_range": round(float(max(ss) - min(ss)), 3),
                         "S_all": round(disp(Z), 3),
                         "abs_d_annot": round(float(np.linalg.norm(Z.mean(0))), 3)}
            print("  s%d %-22s 窗 %3d S@50 %.3f（极差 %.2f）|d| %.3f（%.0fs）"
                  % (scene, d.name, len(rows), res[key0]["S50"], res[key0]["S50_range"],
                     res[key0]["abs_d_annot"], time.time() - t0), flush=True)
            CACHE.write_text(json.dumps(cache), encoding="utf-8")
            OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    CACHE.write_text(json.dumps(cache), encoding="utf-8")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n=== 分场景汇总（只比色散；|d| 跨场景不可引用，纪律 ⑲）===")
    med = {}
    for scene in (2, 3, 4, 5):
        vals = [v["S50"] for k, v in res.items() if isinstance(v, dict) and v.get("scene") == scene]
        if not vals:
            print("  s%d：无合格池" % scene)
            continue
        med["s%d" % scene] = float(np.median(vals))
        print("  s%d：池 %2d 个，S@50 %.3f–%.3f，中位 **%.3f**，≤4.038 的 %d 个"
              % (scene, len(vals), min(vals), max(vals), np.median(vals),
                 sum(1 for x in vals if x <= 4.038)))
    if med:
        lo, hi = min(med.values()), max(med.values())
        allvals = [v["S50"] for v in res.values() if isinstance(v, dict) and "S50" in v]
        print("\n场景中位：%s" % "，".join("%s %.3f" % (k, v) for k, v in med.items()))
        print("场景间中位极差：%.3f（判据 R3 ≤0.5 / R4 >0.5）" % (hi - lo))
        print("全部池 ≤4.038 的个数：%d / %d" % (sum(1 for x in allvals if x <= 4.038), len(allvals)))
        res["_summary"] = {"median": med, "range": hi - lo,
                           "n_pools": len(allvals),
                           "n_le": int(sum(1 for x in allvals if x <= 4.038))}
        OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
