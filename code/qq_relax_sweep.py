"""P119：放宽普查（预注册 `plans/417`）——找"同时压住两侧"的历史配置。

统一 n=20、10 次抽样；零 LLM 调用。
用法：python -u -X utf8 code/qq_relax_sweep.py [每池最多文件=40]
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
CACHE = ROOT / "results" / "qq_relax_feats.json"
OUT = ROOT / "results" / "qq_relax_sweep.json"
POOL = ROOT / "results" / "pool_n19"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
NFIX, DRAWS, MIN_FILES, MIN_WIN = 20, 10, 30, 20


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


def deff(Z):
    lam = np.clip(np.linalg.eigvalsh(np.cov(Z, rowvar=False))[::-1], 0, None)
    s = lam.sum()
    return float(s * s / float((lam ** 2).sum())) if s > 0 else float("nan")


def main(argv: list[str]) -> int:
    cap = int(argv[0]) if argv else 40
    hum = json.loads(WIN.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    mu, sd = Hall.mean(0), Hall.std(0, ddof=1)
    rng = np.random.default_rng(20261207)

    # 人类带 @n=20
    hs = {}
    for a in sorted(H):
        Z = (H[a] - mu) / sd
        vals = [disp(Z[rng.choice(len(Z), NFIX, False)]) for _ in range(DRAWS)]
        hs[a] = float(np.mean(vals))
    band20 = max(hs.values())
    print("人类带 @n=20：%s ⇒ 上界 %.3f（n=120 时为 4.038）"
          % ({k: round(v, 3) for k, v in hs.items()}, band20))

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    res = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    t0 = time.time()
    for d in sorted([x for x in POOL.iterdir() if x.is_dir()]):
        if d.name in res:
            continue
        files = sorted(d.glob("s1c*.md"))[:cap]
        if len(files) < MIN_FILES:
            continue
        rows = []
        for p in files:
            ck = "%s|%s" % (d.name, p.name)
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
        Ss, Ds = [], []
        for _ in range(DRAWS):
            idx = rng.choice(len(Z), NFIX, False)
            W = Z[idx]
            Ss.append(disp(W)); Ds.append(deff(W))
        res[d.name] = {"windows": len(rows), "files": len(files),
                       "S20": round(float(np.mean(Ss)), 3),
                       "S20_range": round(float(max(Ss) - min(Ss)), 3),
                       "deff": round(float(np.mean(Ds)), 3),
                       "deff_range": round(float(max(Ds) - min(Ds)), 3)}
        print("  %-22s S@20 %.3f D_eff %.3f（%.0fs）"
              % (d.name, res[d.name]["S20"], res[d.name]["deff"], time.time() - t0), flush=True)
        if len(res) % 5 == 0:
            CACHE.write_text(json.dumps(cache), encoding="utf-8")
            OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    CACHE.write_text(json.dumps(cache), encoding="utf-8")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    ok = {k: v for k, v in res.items() if "S20" in v}
    print("\n合格池 %d 个" % len(ok))
    if not ok:
        return 0
    thr = band20 + 0.2
    hit = {k: v for k, v in ok.items() if v["deff"] <= 3.0 and v["S20"] <= thr}
    inband = {k: v for k, v in ok.items() if v["S20"] <= band20}
    print("人类带上界@20 = %.3f，判定阈（带+0.2）= %.3f" % (band20, thr))
    print("F1 候选（D_eff≤3.0 且 S@20≤阈）：%d 个" % len(hit))
    for k, v in sorted(hit.items(), key=lambda kv: kv[1]["S20"]):
        print("  %-22s D_eff %.3f S@20 %.3f" % (k, v["deff"], v["S20"]))
    print("全部池中 S@20 ≤ 带上界的：%d 个 %s"
          % (len(inband), [(k, round(v["S20"], 2), round(v["deff"], 2)) for k, v in
                           sorted(inband.items(), key=lambda kv: kv[1]["S20"])[:8]]))
    if hit:
        vd = "F1 ❗ 存在两者都好的历史配置：%s" % list(hit)[:4]
    else:
        vd = "F2 ✅ 无任何历史配置同时压住两侧"
    if inband:
        vd += "｜F3 ❗ 有池已在带内（需先复现）：%s" % list(inband)[:4]
    print("\n==> " + vd)
    res["_summary"] = {"band20": band20, "pools": len(ok), "n_hit": len(hit),
                       "n_inband": len(inband), "verdict": vd}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
