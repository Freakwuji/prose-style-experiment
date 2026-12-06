"""P109：同配置 `r64a` 跨场景色散（预注册 `plans/397`）。带增量缓存。"""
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
CACHE = ROOT / "results" / "qq_cross_scene_feats.json"
OUT = ROOT / "results" / "qq_cross_scene.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
N = 100
TAG = "r64a"
SCENES = ["s1", "s2", "s3", "s4", "s5"]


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
    d = POOL / TAG
    out = {}
    for sc in SCENES:
        files = sorted(d.glob("%sc*.md" % sc))
        rows = []
        for p in files:
            if len(rows) >= N:
                break
            key = "%s|%s" % (sc, p.name)
            if key in cache:
                rows.append(cache[key])
                continue
            ws = windows(read(p))
            if not ws:
                continue
            ft = B.feat(ws[0])
            row = [ft[k] for k in AX]
            cache[key] = row
            rows.append(row)
            if len(rows) % 10 == 0:
                CACHE.write_text(json.dumps(cache), encoding="utf-8")
                print("  %s %d/%d（%.0fs）" % (sc, len(rows), N, time.time() - t0), flush=True)
        CACHE.write_text(json.dumps(cache), encoding="utf-8")
        if len(rows) < 50:
            print("  %s 文件 %d → 窗 %d（不足 50，跳过）" % (sc, len(files), len(rows)), flush=True)
            continue
        Z = (np.array(rows, float) - mu) / sd
        D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
        iu = np.triu_indices(len(Z), 1)
        S = float(D[iu].mean())
        dd = float(np.linalg.norm(Z.mean(0)))
        out[sc] = {"files": len(files), "windows": len(rows),
                   "yield": len(rows) / max(1, len(files)), "dispersion": S, "abs_d": dd}
        print("  %s 文件 %d → 窗 %d（产出率 %.2f）｜色散 %.3f ｜|d| %.3f"
              % (sc, len(files), len(rows), out[sc]["yield"], S, dd), flush=True)

    print("\n%-4s %5s %5s %8s %8s" % ("场景", "文件", "窗", "色散S", "|d|"))
    for sc in SCENES:
        if sc not in out:
            print("  %-4s 未测" % sc)
            continue
        v = out[sc]
        print("  %-4s %5d %5d %8.3f %8.3f" % (sc, v["files"], v["windows"], v["dispersion"], v["abs_d"]))

    S = [v["dispersion"] for v in out.values() if v["yield"] >= 0.5]
    used = [sc for sc, v in out.items() if v["yield"] >= 0.5]
    if len(S) >= 2:
        rng = max(S) - min(S)
        print("\n可比场景（产出率≥0.5）：%s；色散极差 %.3f" % (used, rng))
        if rng <= 0.5:
            vd = "E1 ✅ 「宽」是模型/配方属性，可跨场景引用"
        elif rng > 1.0:
            vd = "E2 ❗ 「宽」依赖场景 ⇒「宽且偏」须限定 s1"
        else:
            vd = "E3 极差 0.5–1.0，只报数"
        print("==> " + vd)
        out["_range"] = rng
        out["_used"] = used
        out["_verdict"] = vd
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
