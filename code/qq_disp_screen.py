"""P108：色散再筛 —— 5 个 s1 配置的类内两两距离（预注册 `plans/395`）。

带增量缓存（纪律 ⑰）：每 10 窗落盘一次，中断可续。
"""
from __future__ import annotations

import json
import re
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
CACHE = ROOT / "results" / "qq_disp_screen_feats.json"
OUT = ROOT / "results" / "qq_disp_screen.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
N = 100
TAGS = ["s1_lean6_200", "s1_h2_8key_200", "s1_lean6_long2_200", "r8k_long2_200", "s1_lean6_o3c_400"]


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
    res = {}
    for tag in TAGS:
        d = POOL / tag
        if not d.exists():
            print("❗缺目录 %s" % tag)
            continue
        files = sorted(d.glob("s1c*.md"))
        got = []
        for p in files:
            if len(got) >= N:
                break
            txt = read(p)
            ws = windows(txt)
            if not ws:
                continue
            key = "%s|%s" % (tag, p.name)
            if key in cache:
                got.append(cache[key])
                continue
            ft = B.feat(ws[0])                      # 每窗只算一次
            row = [ft[k] for k in AX]
            cache[key] = row
            got.append(row)
            if len(got) % 10 == 0:
                CACHE.write_text(json.dumps(cache), encoding="utf-8")
                print("  %-22s %d/%d（%.0fs）" % (tag, len(got), N, time.time() - t0), flush=True)
        CACHE.write_text(json.dumps(cache), encoding="utf-8")
        res[tag] = {"files": len(files), "windows": len(got), "rows": got}
        print("  %-22s 文件 %d → 窗 %d（产出率 %.2f）" % (tag, len(files), len(got), len(got) / max(1, len(files))), flush=True)

    print("\n%-24s %5s %5s %8s %8s" % ("配置", "文件", "窗", "色散 S", "|d|"))
    out = {}
    for tag, v in res.items():
        if v["windows"] < 50:
            print("  %-22s 窗数不足，跳过" % tag)
            continue
        Z = (np.array(v["rows"], float) - mu) / sd
        D = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
        iu = np.triu_indices(len(Z), 1)
        S = float(D[iu].mean())
        dd = float(np.linalg.norm(Z.mean(0)))
        out[tag] = {"files": v["files"], "windows": v["windows"],
                    "yield": v["windows"] / max(1, v["files"]), "dispersion": S, "abs_d": dd}
        print("  %-22s %5d %5d %8.3f %8.3f" % (tag, v["files"], v["windows"], S, dd))

    HMAX = 4.038
    lo = [k for k, v in out.items() if v["dispersion"] <= HMAX]
    print("\n人类色散带上界 %.3f；≤上界的配置：%s" % (HMAX, lo if lo else "无"))
    vd = "D1 ✅ 宽度可由配置压低" if lo else "D2 所有配置都宽于人类最大 ⇒ 宽度是生成族系统属性"
    print("==> " + vd)

    # 色散 vs |d| 秩相关
    if len(out) >= 3:
        ks = list(out)
        a = np.array([out[k]["dispersion"] for k in ks])
        b = np.array([out[k]["abs_d"] for k in ks])
        ra = np.argsort(np.argsort(a)); rb = np.argsort(np.argsort(b))
        rho = float(np.corrcoef(ra, rb)[0, 1])
        print("色散 vs |d| 的 Spearman ρ = %.2f（n=%d，仅供参考，样本太小）" % (rho, len(ks)))
        out["_rho"] = rho
        out["_verdict"] = vd
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
