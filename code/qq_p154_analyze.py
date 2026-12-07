"""P154 分析：P153（items 0–19）+ P154（items 20–39）合并成 40 篇估计。

每 (pair, cond) 的准确率 = 40 items × 5 窗 × 2 顺序 = 400 次判定；
Δ = acc(nosim) − acc(lean6)；合并 = 6 对均值；
区间：按 item 聚类 bootstrap（40 个簇），4000 次。
预期：SE ≈ 0.086/√2 ≈ 0.061，CI 半宽 ≈ 0.049（相对 P153 的 0.069）。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SRCS = [ROOT / "results" / "qq_p153_rank5.json",
        ROOT / "results" / "qq_p154_items20.json"]
OUT = ROOT / "results" / "qq_p154_combined_summary.json"
PAIRS = ["A", "B", "C", "D", "E", "F"]
NBOOT = 4000


def load() -> dict:
    rec = {}
    for si, f in enumerate(SRCS):
        if not f.exists():
            print("缺 %s" % f.name)
            continue
        d = json.loads(f.read_text(encoding="utf-8"))["records"]
        for k, v in d.items():
            v = dict(v)
            v["item"] = v["item"] + 0  # 两个文件已分别存 0–19 / 20–39
            rec["%d|%s" % (si, k)] = v
    return rec


def main() -> int:
    rec = load()
    if not rec:
        return 1
    items = sorted({r["item"] for r in rec.values()})
    print("记录 %d 条，item 覆盖 %d 个（%d–%d）" % (len(rec), len(items), items[0], items[-1]))

    per, byitem = {}, {}
    for p in PAIRS:
        per[p] = {}
        for cond in ("lean6", "nosim"):
            rs = [r for r in rec.values() if r["pair"] == p and r["cond"] == cond]
            per[p][cond] = float(np.mean([r["correct"] for r in rs])) if rs else float("nan")
            g = {}
            for r in rs:
                g.setdefault(r["item"], []).append(r["correct"])
            byitem[(p, cond)] = {k: float(np.mean(v)) for k, v in g.items()}
        print("  %s  lean6 %.3f  +nosim %.3f  Δ %+.3f  (n/条件=%d)"
              % (p, per[p]["lean6"], per[p]["nosim"],
                 per[p]["nosim"] - per[p]["lean6"],
                 sum(1 for r in rec.values() if r["pair"] == p and r["cond"] == "lean6")))

    ds = np.array([per[p]["nosim"] - per[p]["lean6"] for p in PAIRS])
    print("\n合并 Δ = %+.3f（正向 %d/6）  逐对 SD = %.4f" % (ds.mean(), (ds > 0).sum(), ds.std(ddof=1)))

    rng = np.random.default_rng(1540)
    bs = []
    for _ in range(NBOOT):
        vals = []
        for p in PAIRS:
            a = {}
            for cond in ("lean6", "nosim"):
                g = byitem[(p, cond)]
                ks = list(g)
                pick = rng.choice(len(ks), len(ks), replace=True)
                a[cond] = float(np.mean([g[ks[i]] for i in pick]))
            vals.append(a["nosim"] - a["lean6"])
        bs.append(np.mean(vals))
    lo, hi = np.percentile(bs, [2.5, 97.5])
    print("item 聚类 bootstrap 95%%CI = [%+.3f, %+.3f]，半宽 %.3f（含 0？%s）"
          % (lo, hi, (hi - lo) / 2, "是" if lo <= 0 <= hi else "否"))

    res = {"n_records": len(rec), "n_items": len(items),
           "per_pair": {p: {c: round(per[p][c], 4) for c in ("lean6", "nosim")} for p in PAIRS},
           "delta": {p: round(float(d), 4) for p, d in zip(PAIRS, ds)},
           "mean_d": round(float(ds.mean()), 4), "n_pos": int((ds > 0).sum()),
           "ci": [round(float(lo), 4), round(float(hi), 4)],
           "ci_halfwidth": round(float((hi - lo) / 2), 4),
           "includes_zero": bool(lo <= 0 <= hi)}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
