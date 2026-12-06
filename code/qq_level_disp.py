"""P131：轴的「水平」是否预测色散（跨池，补 P130 的理想界归因）。

理想界说"清零某轴方差能降 S"；本实验问**该轴的均值水平**是否也与 S 同向
（若同向，则该轴既是方差载体、也是水平载体，压水平就能压色散）。
零 LLM，用缓存特征。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
FEATS = [ROOT / "results" / "qq_pool_sweep_feats.json",
         ROOT / "results" / "qq_disp_screen_feats.json",
         ROOT / "results" / "qq_relax_feats.json",
         ROOT / "results" / "qq_axis_robustness_feats.json",
         ROOT / "results" / "qq_arrange_feats.json"]
TEN = ROOT / "results" / "qq_axis_tension.json"
WINF = ROOT / "results" / "qq_human_win_feats.json"
LIU = ROOT / "results" / "qq_liu_win_feats.json"
OUT = ROOT / "results" / "qq_level_disp.json"


def main() -> int:
    # 人类各轴均值（锚）
    hum = json.loads(WINF.read_text(encoding="utf-8"))
    liu = json.loads(LIU.read_text(encoding="utf-8"))
    H = {a: np.array(v, float)[:120] for a, v in hum.items()}
    H["刘慈欣"] = np.array([liu[str(i)] for i in range(120)], float)
    Hall = np.vstack([H[a] for a in sorted(H)])
    hmu = Hall.mean(0)
    # 注意 qq_human_win_feats 的列顺序与 AX7 一致（O3c,O3,S1,C2,C,Bc,ci）
    print("人类各轴均值：%s" % {a: round(float(hmu[i]), 2) for i, a in enumerate(AX7)})

    cache: dict[str, list] = {}
    for p in FEATS:
        if not p.exists():
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for k, v in d.items():
            if "|" in k and isinstance(v, list) and len(v) == 7:
                cache.setdefault(k, v)
    s7 = {r["tag"]: r["S7"] for r in json.loads(TEN.read_text(encoding="utf-8"))["rows"]}

    rows = []
    for tag, S in sorted(s7.items()):
        keys = [k for k in cache if k.startswith(tag + "|")]
        if len(keys) < 15:
            continue
        M = np.array([cache[k] for k in keys], float)
        rows.append((tag, S, M.mean(0)))
    print("可用池 %d" % len(rows))
    if len(rows) < 12:
        print("样本不足")
        return 1

    Y = np.array([r[1] for r in rows])
    M = np.array([r[2] for r in rows])          # n × 7 各轴均值
    print("\n=== 单变量：轴均值的对数 vs 色散 S7 ===")
    out = {}
    for i, ax in enumerate(AX7):
        x = M[:, i]
        r = float(np.corrcoef(x, Y)[0, 1])
        # 用对数（S1/ci/C 都是计数型，可能有长尾）
        xl = np.log1p(np.maximum(x, 0))
        rl = float(np.corrcoef(xl, Y)[0, 1])
        out[ax] = {"r": round(r, 3), "r_log": round(rl, 3),
                   "mean": round(float(x.mean()), 2), "human": round(float(hmu[i]), 2)}
        print("  %-4s 池均值 %7.2f（人类 %6.2f）  r=%+.3f  r(log)=%+.3f"
              % (ax, x.mean(), hmu[i], r, rl))

    # 多元：7 轴均值 → S7
    X = np.column_stack([np.ones(len(M)), M])
    beta, *_ = np.linalg.lstsq(X, Y, rcond=None)
    pred = X @ beta
    r2 = 1 - float(((Y - pred) ** 2).sum() / ((Y - Y.mean()) ** 2).sum())
    print("\n=== 多元（7 轴均值 → S7）：R² = %.3f（n=%d，7 变量）===" % (r2, len(M)))
    for ax, b in zip(AX7, beta[1:]):
        print("  %-4s β = %+.3f" % (ax, b))
    out["_r2"] = round(r2, 3)
    out["_n"] = len(M)

    # 最强单变量 x 与 S 的散点摘要（四分位）
    key = max(AX7, key=lambda a: abs(out[a]["r_log"]))
    i = AX7.index(key)
    x = np.log1p(np.maximum(M[:, i], 0))
    q = np.quantile(x, [0, 0.25, 0.5, 0.75, 1.0])
    print("\n最强单变量：%s（r_log=%+.3f）——按该轴水平四分组的 S7 中位数：" % (key, out[key]["r_log"]))
    for k in range(4):
        sel = (x >= q[k]) & (x <= q[k + 1] if k == 3 else x < q[k + 1])
        if sel.sum():
            print("  Q%d（%s %.2f–%.2f）⇒ S7 中位 %.3f（%d 池）"
                  % (k + 1, key, np.expm1(q[k]), np.expm1(q[k + 1]),
                     float(np.median(Y[sel])), int(sel.sum())))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
