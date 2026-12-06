# -*- coding: utf-8 -*-
"""`short2`（4–6 个 ≤8 字短句）兑现了多少？（`plans/363` 预注册的执行脚本，零调用）

测量：短句数 = split_sents 里汉字数 ≤8 的句子条数。
判据（写死在 `plans/363` §四）：
  主：Δ=均值(short2)−均值(对照)，MDE=2.8√(v1/120+v2/120)；Δ>MDE ⇒ 抬高；否则未能证明。
  副：P(短句数∈[4,6]) ≥80% ⇒ 规格被满足。
  不可解释分支：对照臂中位数已在 [4,6] 内 ⇒ 只报数不下结论。

用法：python -X utf8 code/qa_shortquota_check.py
"""
from __future__ import annotations

import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K  # noqa: E402

A = "a_s4_long2"          # 对照（无 short2）
B = "a_s4_long2_short2"   # + short2


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def short_counts(tag):
    d = ROOT / "results" / "pool_n19" / tag
    out = []
    for f in sorted(d.glob("s4c*.md")):
        if ".skel" in f.name or ".meta" in f.name:
            continue
        t = f.read_text(encoding="utf-8-sig")
        ss = K.split_sents(t)
        out.append(sum(1 for s in ss if len(K.hz(s)) <= 8))
    return out


def stats(xs):
    n = len(xs)
    mu = sum(xs) / n
    var = sum((x - mu) ** 2 for x in xs) / (n - 1) if n > 1 else 0.0
    return mu, var, n


def main() -> int:
    ca, cb = short_counts(A), short_counts(B)
    if not ca or not cb:
        print("缺臂：A=%d B=%d" % (len(ca), len(cb)))
        return 0

    for tag, cs in ((A, ca), (B, cb)):
        mu, var, n = st.mean(cs), st.variance(cs) if len(cs) > 1 else 0.0, len(cs)
        inr = sum(1 for c in cs if 4 <= c <= 6)
        lo, hi = wilson(inr, n)
        print("%-22s n=%3d  均值=%5.2f SD=%4.2f 中位=%4.1f  在[4,6]内=%3d(%3.0f%%, CI[%.0f,%.0f])"
              % (tag, n, mu, var ** 0.5, st.median(cs), inr, 100.0 * inr / n,
                 100 * lo, 100 * hi))
        print("     分布（短句数:篇数）：%s"
              % ", ".join("%d:%d" % (k, cs.count(k)) for k in sorted(set(cs))))

    ma, va, na = stats(ca)
    mb, vb, nb = stats(cb)
    d = mb - ma
    mde = 2.8 * math.sqrt(va / na + vb / nb)
    print("\n主判据：Δ = %.2f 句（short2 − 对照），MDE = %.2f 句，z = %.2f"
          % (d, mde, abs(d) / mde if mde else 0))

    med_a = st.median(ca)
    print("\n不可解释分支检查（`plans/363` §四）：对照臂中位数 = %.1f" % med_a)
    if 4 <= med_a <= 6:
        print("⇒ **落在不可解释分支**：对照臂本身已在 [4,6] 内，指令只是维持现状。")
        print("   **本批只报数，不下\"兑现多少\"的结论；`short2` 不能当第三条证据。**")
        return 0

    if d > mde:
        print("判决：**short2 抬高了短句数**（Δ>MDE）。")
    else:
        print("判决：**未能证明** short2 抬高了短句数（Δ≤MDE，含 Δ<0 的情形）。")

    # 兑现比例：规格中位 5，对照均值 ma ⇒ 若要到达 5，需 +（5−ma）
    need = 5.0 - ma
    if abs(need) > 1e-9:
        print("兑现比例 = Δ / 规格所需 = %.2f / %.2f = **%.0f%%**"
              % (d, need, 100.0 * d / need) if need > 0 else
              "规格要求**减少**短句（对照已超上限），兑现比例不适用")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
