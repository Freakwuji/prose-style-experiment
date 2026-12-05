# -*- coding: utf-8 -*-
"""多场景/多批的合并估计（inverse-variance meta-analysis，只读零调用）。

动机：单个场景 n=120 时 `O3c` 的 MDE≈5.8，而实测效应只有 3–7 ⇒ 单场景都不可判。
若把这些对子视为**独立重复**，合并后 SE 下降，可给出一个正式检验。

估计量：
  每对子：Δ_mean = mean(A) − mean(B)，SE_i = √(v_A/n_A + v_B/n_B)
  固定效应：Δ̄ = Σ(w_i·Δ_i)/Σw_i，w_i = 1/SE_i²，SE(Δ̄) = 1/√Σw_i
  Cochran Q = Σw_i(Δ_i−Δ̄)²，df = k−1；I² = max(0, (Q−df)/Q)

MDE 用统一公式：2.8·SE(Δ̄)。

用法：
  python -X utf8 code/qa_pool_meta.py --ax O3c \
      --pair s1:a_p20_s1_base:a_p20_s1_nodense \
      --pair s2:a_p17_s2_base:a_p17_s2_nodense
  python -X utf8 code/qa_pool_meta.py --ax len --ax O3c --pair ... --json qa_pool_meta
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import statistics as st
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import qa_metrics as Q  # noqa: E402


def pool(rows):
    ws, ds = [], []
    for r in rows:
        v = st.pvariance(r["a"]) / len(r["a"]) + st.pvariance(r["b"]) / len(r["b"])
        se = math.sqrt(v)
        ws.append(1.0 / v if v > 0 else 0.0)
        ds.append(r["mean_a"] - r["mean_b"])
    sw = sum(ws)
    point = sum(w * d for w, d in zip(ws, ds)) / sw
    se = math.sqrt(1.0 / sw)
    q = sum(w * (d - point) ** 2 for w, d in zip(ws, ds))
    df = max(1, len(rows) - 1)
    i2 = max(0.0, (q - df) / q) if q > 0 else 0.0
    return dict(point=point, se=se, ci=[point - 1.96 * se, point + 1.96 * se],
                mde=2.8 * se, q=q, df=df, i2=i2, k=len(rows),
                weights=[w / sw for w in ws],
                per_piece=[d for d in ds])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ax", action="append", required=True)
    ap.add_argument("--pair", action="append", required=True, help="标签:tagA:tagB")
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    parsed = []
    for spec in a.pair:
        parts = spec.split(":")
        if len(parts) != 3:
            raise SystemExit("!! --pair 需要 标签:A:B：%s" % spec)
        parsed.append(parts)

    out = {}
    for ax in a.ax:
        print("\n===== 轴 %s =====" % ax)
        rows = []
        for label, ta, tb in parsed:
            A, B = Q.load(ta), Q.load(tb)
            if not A or not B:
                raise SystemExit("!! 空臂 %s / %s" % (ta, tb))
            rows.append(dict(label=label, a=Q.col(A, ax), b=Q.col(B, ax),
                             mean_a=sum(Q.col(A, ax)) / len(A),
                             mean_b=sum(Q.col(B, ax)) / len(B),
                             n_a=len(A), n_b=len(B)))
            d = rows[-1]["mean_a"] - rows[-1]["mean_b"]
            se = math.sqrt(st.pvariance(rows[-1]["a"]) / len(A)
                           + st.pvariance(rows[-1]["b"]) / len(B))
            print("  %-4s n=%d/%d  Δ均值=%+7.2f  SE=%5.2f  MDE=%5.2f"
                  % (label, len(A), len(B), d, se, 2.8 * se))
        p = pool(rows)
        print("  ── 合并 k=%d   Δ̄=%+.2f  CI[%+.2f, %+.2f]  SE=%.2f  MDE=%.2f"
              % (p["k"], p["point"], p["ci"][0], p["ci"][1], p["se"], p["mde"]))
        print("     Q=%.2f df=%d  I²=%.1f%%  ⇒ %s"
              % (p["q"], p["df"], 100 * p["i2"],
                 "同质，可合并" if p["i2"] < 50 else "异质，合并需谨慎"))
        out[ax] = p
    if a.json:
        o = pathlib.Path("results") / (a.json.replace(".json", "") + ".json")
        o.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\n落盘：%s" % o)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
