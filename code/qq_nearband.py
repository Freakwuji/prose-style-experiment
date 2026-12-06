"""P115：s3 近带线索定向复测 + 人类带的 n 敏感性（预注册 `plans/410`）。

零 LLM 调用：机器侧读全量文件，人类侧读既有 120 窗特征。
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
CACHE = ROOT / "results" / "qq_nearband_feats.json"
OUT = ROOT / "results" / "qq_nearband.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
TARGETS = ["v4e", "v4g", "zero60f"]
NS = (50, 80, 120)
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


def draws(Z, n, rng):
    if len(Z) < n:
        return None
    vals = [disp(Z[rng.choice(len(Z), n, False)]) for _ in range(DRAWS)]
    return {"n": n, "mean": float(np.mean(vals)), "min": float(np.min(vals)),
            "max": float(np.max(vals)), "all_le": bool(max(vals) <= 4.038)}


def main() -> int:
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack(list(H.values()))
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    rng = np.random.default_rng(20261207)
    out = {"human": {}, "machine": {}}

    # ---- 人类带的 n 敏感性 ----
    print("=== 人类色散随 n 变化（每作者）===")
    for name, Z0 in H.items():
        Z = (Z0 - mu) / sd
        row = {}
        for n in NS:
            d = draws(Z, n, rng)
            if d:
                row["n%d" % n] = round(d["mean"], 3)
        out["human"][name] = row
        print("  %-6s %s" % (name, row))
    band = {}
    for n in NS:
        vals = [out["human"][a]["n%d" % n] for a in out["human"] if "n%d" % n in out["human"][a]]
        band["n%d" % n] = [round(min(vals), 3), round(max(vals), 3)]
    out["human_band"] = band
    print("  人类带：%s" % band)
    spread = max(band[k][1] for k in band) - min(band[k][1] for k in band)
    print("  上界在 n=50/120 间的极差：%.3f（H1 ≤0.3 / H2 >0.3）" % spread)
    out["human_upper_spread"] = round(spread, 3)

    # ---- 机器近带池 ----
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    print("\n=== 近带池（全量文件）===")
    for tag in TARGETS:
        files = sorted((POOL / tag).glob("s3c*.md"))
        rows = []
        t0 = time.time()
        for p in files:
            ck = "%s|%s" % (tag, p.name)
            if ck in cache:
                rows.append(cache[ck]); continue
            ws = windows(read(p))
            if not ws:
                continue
            ft = B.feat(ws[0])
            row = [ft[k] for k in AX]
            cache[ck] = row
            rows.append(row)
        CACHE.write_text(json.dumps(cache), encoding="utf-8")
        if len(rows) < 50:
            print("  %-8s 窗仅 %d，跳过" % (tag, len(rows)))
            continue
        Z = (np.array(rows, float) - mu) / sd
        rec = {"files": len(files), "windows": len(rows),
               "yield": round(len(rows) / max(1, len(files)), 3)}
        for n in NS:
            d = draws(Z, n, rng)
            if d:
                rec["n%d" % n] = {"mean": round(d["mean"], 3), "min": round(d["min"], 3),
                                  "max": round(d["max"], 3), "all_le": d["all_le"]}
        out["machine"][tag] = rec
        print("  %-8s 窗 %3d/%d（产出 %.2f，%.0fs）%s"
              % (tag, len(rows), len(files), rec["yield"], time.time() - t0,
                 " ".join("n%d=%.3f[%.3f,%.3f]%s" % (n, rec["n%d" % n]["mean"],
                                                     rec["n%d" % n]["min"], rec["n%d" % n]["max"],
                                                     "✅" if rec["n%d" % n]["all_le"] else "")
                          for n in NS if "n%d" % n in rec)), flush=True)

    v = out["machine"].get("v4e", {}).get("n120")
    if v:
        if v["all_le"]:
            vd = "N1 ❗ 首次进带（需第二批复现）"
        elif v["mean"] <= 4.25:
            vd = "N2 边界：接近但未进带"
        else:
            vd = "N3 撤回：此前 4.156 是小样本波动"
        print("\n==> v4e @n120 = %.3f [%.3f,%.3f] ⇒ %s" % (v["mean"], v["min"], v["max"], vd))
        out["_verdict"] = vd
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
