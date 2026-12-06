"""P125：13 根排列轴上的配置间差异（预注册 `plans/424`）。

人类基准：700 字窗（`plans/423 §三`）。机器：每池最多 60 篇，n=40×5。零 LLM。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import h_band as HB  # noqa: E402

OUT = ROOT / "results" / "qq_arrange_sweep.json"
CACHE = ROOT / "results" / "qq_arrange_feats.json"
HBASE = ROOT / "results" / "qq_arrange_human_base.json"
POOL = ROOT / "results" / "pool_n19"
NFIX, DRAWS, CAP, MINW = 40, 5, 60, 40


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


def human_base(rng):
    """700 字人类窗 → 13 轴基准 + 每人 S。"""
    if HBASE.exists():
        return json.loads(HBASE.read_text(encoding="utf-8"))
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
        if len(Z) < NFIX:
            continue
        hs[a] = float(np.mean([disp(Z[rng.choice(len(Z), NFIX, False)]) for _ in range(DRAWS)]))
    base = {"axes": keys, "mu": mu.tolist(), "sd": sd.tolist(),
            "human": {a: {"n": len(bya[a]), "S": round(v, 3)} for a, v in hs.items()},
            "band": round(max(hs.values()), 3)}
    HBASE.write_text(json.dumps(base, ensure_ascii=False, indent=1), encoding="utf-8")
    return base


def main() -> int:
    rng = np.random.default_rng(20261207)
    base = human_base(rng)
    keys, mu, sd = base["axes"], np.array(base["mu"]), np.array(base["sd"])
    print("人类基准（700 字窗）：%s ⇒ 上界 %.3f"
          % ({a: v["S"] for a, v in base["human"].items()}, base["band"]))

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    res = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    t0 = time.time()
    for d in sorted([x for x in POOL.iterdir() if x.is_dir()]):
        if d.name in res:
            continue
        files = sorted(d.glob("s1c*.md"))[:CAP]
        vecs = []
        for p in files:
            ck = "%s|%s" % (d.name, p.name)
            if ck in cache:
                vecs.append(cache[ck]); continue
            a = HB.axes(read(p))
            if not a:
                continue
            v = [float(a[k]) for k in keys]
            cache[ck] = v
            vecs.append(v)
        if len(vecs) < MINW:
            continue
        Z = (np.array(vecs, float) - mu) / sd
        vals = [disp(Z[rng.choice(len(Z), NFIX, False)]) for _ in range(DRAWS)]
        res[d.name] = {"windows": len(vecs), "S": round(float(np.mean(vals)), 3),
                       "range": round(float(max(vals) - min(vals)), 3)}
        if len(res) % 10 == 0:
            CACHE.write_text(json.dumps(cache), encoding="utf-8")
            OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
            print("  … %d 池（%.0fs）" % (len(res), time.time() - t0), flush=True)
    CACHE.write_text(json.dumps(cache), encoding="utf-8")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    ok = {k: v for k, v in res.items() if "S" in v}
    S = np.array([v["S"] for v in ok.values()])
    print("\n合格池 %d；S 均值 %.3f 中位 %.3f 极差 %.3f（min %.3f @ %s，max %.3f @ %s）"
          % (len(ok), S.mean(), np.median(S), S.max() - S.min(), S.min(),
             min(ok, key=lambda k: ok[k]["S"]), S.max(), max(ok, key=lambda k: ok[k]["S"])))
    inner = float(np.mean([v["range"] for v in ok.values()]))
    print("池内抽样极差均值 %.3f ⇒ 池间/池内 = %.2f" % (inner, (S.max() - S.min()) / inner))
    print("人类带 %.3f；机器最低 %.3f（距带 %.3f）" % (base["band"], S.min(), S.min() - base["band"]))
    qw = {k: v for k, v in ok.items() if "qwen" in k}
    if qw:
        print("qwen 池：%s" % {k: v["S"] for k, v in qw.items()})

    span = float(S.max() - S.min())
    if span < 0.30:
        v = "N1 ❗排列均匀与配置无关（极差 %.3f < 0.30）" % span
    elif span <= 0.60:
        v = "N2 配置有影响但很小（极差 %.3f）" % span
    else:
        v = "N3 排列宽度可调（极差 %.3f）" % span
    print("\n==> " + v)
    res["_summary"] = {"pools": len(ok), "S_min": round(float(S.min()), 3),
                       "S_max": round(float(S.max()), 3), "span": round(span, 3),
                       "inner_range": round(inner, 3), "band": base["band"],
                       "verdict": v, "qwen": {k: v2["S"] for k, v2 in qw.items()}}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
