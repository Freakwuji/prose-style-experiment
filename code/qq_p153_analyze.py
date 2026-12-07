"""P153 分析：五窗重判后的判官效应（预注册判据见 code/qq_p153_rank5.py 文件头）。

- 每 (pair, cond) 的准确率 = 20 items × 5 窗 × 2 顺序 = 200 次判定的均值；
- Δ = acc(nosim) − acc(lean6)，逐对；合并 = 6 对均值；
- 区间：按 item 聚类 bootstrap（同一 item 的 10 次判定一起重采样），4000 次；
- 门槛：`plans/452` 实测单对 SD 0.027（每条件 20 单元）⇒ 单元数 ×5 ⇒ 预期 SD ≈ 0.012、门槛 ≈ 0.024。
  同时**实测**本次的 SD（若 6 对同号且 |Δ| 明显超过门槛，则可判）。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "qq_p153_rank5.json"
OUT = ROOT / "results" / "qq_p153_rank5_summary.json"
PAIRS = ["A", "B", "C", "D", "E", "F"]
NBOOT = 4000


def main() -> int:
    rec = json.loads(SRC.read_text(encoding="utf-8"))["records"]
    print("记录 %d 条" % len(rec))
    per = {}
    for p in PAIRS:
        per[p] = {}
        for cond in ("lean6", "nosim"):
            rs = [r for r in rec.values() if r["pair"] == p and r["cond"] == cond]
            per[p][cond] = float(np.mean([r["correct"] for r in rs])) if rs else float("nan")
            print("  %s %-6s acc %.3f  (n=%d)" % (p, cond, per[p][cond], len(rs)))
    ds = np.array([per[p]["nosim"] - per[p]["lean6"] for p in PAIRS])
    print("\n逐对 Δ: " + "  ".join("%s%+.3f" % (p, d) for p, d in zip(PAIRS, ds)))
    print("合并 Δ = %+.3f（正向 %d/6）  逐对 SD = %.4f  范围 [%+.3f, %+.3f]"
          % (ds.mean(), (ds > 0).sum(), ds.std(ddof=1), ds.min(), ds.max()))

    # item 聚类 bootstrap
    byitem = {}
    for r in rec.values():
        byitem.setdefault((r["pair"], r["cond"]), {}).setdefault(r["item"], []).append(r["correct"])
    rng = np.random.default_rng(20261207)
    bs = []
    for _ in range(NBOOT):
        vals = []
        for p in PAIRS:
            a = {}
            for cond in ("lean6", "nosim"):
                groups = byitem[(p, cond)]
                items = list(groups)
                pick = rng.choice(len(items), len(items), replace=True)
                a[cond] = float(np.mean([np.mean(groups[items[i]]) for i in pick]))
            vals.append(a["nosim"] - a["lean6"])
        bs.append(np.mean(vals))
    lo, hi = np.percentile(bs, [2.5, 97.5])
    print("item 聚类 bootstrap 95%%CI = [%+.3f, %+.3f]（含 0？%s）" % (lo, hi, "是" if lo <= 0 <= hi else "否"))

    gate = 0.055 / np.sqrt(5)          # P152 门槛 ÷ √5（单元数 5 倍）
    obs_sd = float(ds.std(ddof=1))
    print("预期门槛 %.3f（P152 的 0.055 ÷ √5）；本次实测逐对 SD %.4f ⇒ 实测门槛 %.3f"
          % (gate, obs_sd, 2 * obs_sd))

    d1 = abs(ds.mean()) >= 2 * obs_sd
    d2 = (ds > 0).sum() >= 5 or (ds < 0).sum() >= 5
    d3 = not (lo <= 0 <= hi)
    if d1 and d2 and d3:
        v = "可判：Δ = %+.3f，%d/6 同号，CI 不含 0 ⇒ %s" % (
            ds.mean(), max((ds > 0).sum(), (ds < 0).sum()),
            "nosim 提高判官识别率" if ds.mean() > 0 else "nosim 降低判官识别率")
    elif d3 and not d2:
        v = "CI 不含 0 但同号不足（%d/6）⇒ 方向不一致，不可判" % max((ds > 0).sum(), (ds < 0).sum())
    else:
        v = "未过门槛：Δ = %+.3f，实测门槛 %.3f，CI [%+.3f, %+.3f] ⇒ 不可判" % (
            ds.mean(), 2 * obs_sd, lo, hi)
    print("\n==> " + v)

    res = {"n_records": len(rec), "per_pair": {p: {c: round(per[p][c], 4) for c in ("lean6", "nosim")} for p in PAIRS},
           "delta": {p: round(float(d), 4) for p, d in zip(PAIRS, ds)},
           "mean_d": round(float(ds.mean()), 4), "n_pos": int((ds > 0).sum()),
           "sd_per_pair": round(obs_sd, 4), "gate_2sd": round(2 * obs_sd, 4),
           "ci": [round(float(lo), 4), round(float(hi), 4)], "includes_zero": bool(lo <= 0 <= hi),
           "D1": bool(d1), "D2": bool(d2), "D3": bool(d3), "verdict": v}
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
