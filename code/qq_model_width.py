"""P111：跨模型色散对比（预注册 `plans/401`）。

用法（默认只测 qwen 臂，deepseek 对照读自 `qq_temp_feats.json` 缓存）：
  python -u -X utf8 code/qq_model_width.py qm_qwen_100 s1_lean6_200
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
CACHE = ROOT / "results" / "qq_model_width_feats.json"
TOLD = ROOT / "results" / "qq_temp_lever.json"      # 对照组色散结果（不是特征缓存）
OUT = ROOT / "results" / "qq_model_width.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
N = 100
B_ = 600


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
    tags = argv or ["qm_qwen_100", "s1_lean6_200"]
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack(list(H.values()))
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    res = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    rng = np.random.default_rng(13)
    t0 = time.time()
    for tag in tags:
        if tag == "s1_lean6_200":
            continue                        # 对照取自既有结果
        files = sorted((POOL / tag).glob("s1c*.md"))[:N]
        if not files:
            print("❗%s 无文件" % tag)
            continue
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
        if len(rows) < 30:
            print("  %s 窗 %d 太少" % (tag, len(rows)))
            continue
        Z = (np.array(rows, float) - mu) / sd
        obs = disp(Z)
        vals = [disp(Z[rng.choice(len(Z), len(Z), True)]) for _ in range(B_)]
        lo, hi = np.percentile(vals, [2.5, 97.5])
        res[tag] = {"windows": len(rows), "files": len(files),
                    "yield": len(rows) / len(files), "dispersion": obs,
                    "ci": [float(lo), float(hi)], "abs_d": float(np.linalg.norm(Z.mean(0)))}
        print("  %-16s 窗 %d（产出率 %.2f）色散 %.3f CI [%.3f, %.3f] ｜|d| %.3f"
              % (tag, len(rows), res[tag]["yield"], obs, lo, hi, res[tag]["abs_d"]), flush=True)

    # 对照：deepseek 0.85
    told = json.loads(TOLD.read_text(encoding="utf-8")) if TOLD.exists() else {}
    ref = told.get("s1_lean6_200", {}).get("dispersion") if told else None
    q = res.get("qm_qwen_100")
    if q and ref:
        print("\nqwen-flash %.3f [%.3f,%.3f] ｜ deepseek-flash %.3f ｜ 人类带上界 4.038"
              % (q["dispersion"], q["ci"][0], q["ci"][1], ref))
        if q["dispersion"] <= 4.038:
            vd = "M1 ✅ 换模型能压宽度"
        elif q["dispersion"] > ref + 0.5:
            vd = "M3 ❗ 换模型更宽"
        elif q["ci"][0] <= ref <= q["ci"][1]:
            vd = "M2 模型不是宽度杠杆（CI 与 deepseek 重叠）"
        else:
            vd = "M4 CI 不重叠但方向/幅度需复测"
        print("==> " + vd)
        res["_deepseek_ref"] = ref
        res["_verdict"] = vd
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
