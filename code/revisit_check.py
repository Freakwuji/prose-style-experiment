# -*- coding: utf-8 -*-
"""R335 判定：回访表效应是否复现（plans/195 预注册）。

设计：results/gen_v9/nq（有回访表）↔ results/gen_v9/norev（无回访表），
同 6 场景、同硬配额、提示词只差"有没有那张回访表"。

主判据（plans/195 §二，n=6，t.05,df=5 = 2.57）：
  无回访 − 有回访 >= +19 且 t > 2.57  → 确证
  < +19                              → 推翻
  其余                                → 仍不可判

同时报：
  副1 6 对符号一致性
  副2 两臂的结构差异（句长/分句/标点）—— 若结构动了而 b4_char 没动，说明指标钝
  副3 Δ结构量 与 Δb4_char 的相关（n=6，仅作描述，不下结论）

用法：
  python -X utf8 code/revisit_check.py [--json]
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import _gen_v6_c2_check as g          # noqa: E402
from b4_char import b4_char, pearson  # noqa: E402
from clause_density import per_text   # noqa: E402

R = ROOT / "results"
SCENES = {1: "洗衣店", 2: "修鞋摊", 3: "废品站", 4: "后厨", 5: "充电棚", 6: "快递柜"}
CRIT_T5 = 2.57
THRESH = 19.0


def one(p: Path) -> dict:
    t = p.read_text(encoding="utf-8")
    r = g.fn_report(p.name, t)
    return {"b4_char": b4_char(t)["mean_gap_char"], "sent": r["sent_mean"],
            "punct": r["punct_dens"], "clause": per_text(t)["clause_per_1000"]}


def main() -> int:
    rows = []
    for i in sorted(SCENES):
        a = R / "gen_v9" / "nq" / ("sc%d.md" % i)
        b = R / "gen_v9" / "norev" / ("sc%d.md" % i)
        if a.exists() and b.exists():
            rows.append((i, one(a), one(b)))
    if len(rows) < 3:
        print("配对不足：%d" % len(rows))
        return 1

    print("\n   %-12s %8s %8s %8s   %6s %6s"
          % ("场景", "有回访", "无回访", "Δb4c", "Δ句长", "Δ分句"))
    d, ds, dc = [], [], []
    for i, a, b in rows:
        x = b["b4_char"] - a["b4_char"]
        d.append(x); ds.append(b["sent"] - a["sent"]); dc.append(b["clause"] - a["clause"])
        print("   sc%d %-8s %8.1f %8.1f %+8.1f   %+6.2f %+6.1f"
              % (i, SCENES[i], a["b4_char"], b["b4_char"], x,
                 b["sent"] - a["sent"], b["clause"] - a["clause"]))

    n = len(d)
    m, sd = st.mean(d), st.stdev(d)
    se = sd / math.sqrt(n)
    t = m / se
    k = sum(1 for x in d if x > 0)
    ci = CRIT_T5 * se
    print("\n   ── 主判据（plans/195 §二，n=%d 对，临界 t=%.2f）──" % (n, CRIT_T5))
    print("   无回访 − 有回访 = %+.1f  SD %.1f  SE %.1f  t=%+.2f" % (m, sd, se, t))
    print("   95%% CI = [%+.1f, %+.1f]   同向为正 %d/%d" % (m - ci, m + ci, k, n))
    if m >= THRESH and t > CRIT_T5:
        verdict = "确证"
    elif m < THRESH:
        verdict = "推翻"
    else:
        verdict = "仍不可判"
    print("   判定：**%s**" % verdict)

    print("\n   ── 副2 两臂结构差异（结构动了而 b4_char 没动 ⇒ 指标钝）──")
    for tag, key, fmt in (("句长", "sent", "%.2f"), ("分句/千字", "clause", "%.1f"),
                          ("标点密度", "punct", "%.4f"), ("b4_char", "b4_char", "%.1f")):
        av = st.mean([a[key] for _, a, _ in rows])
        bv = st.mean([b[key] for _, _, b in rows])
        print("     %-10s 有回访 %s   无回访 %s   差 %+.3f"
              % (tag, fmt % av, fmt % bv, bv - av))

    print("\n   ── 副3 Δ结构 vs Δb4_char（n=%d，仅描述）──" % n)
    print("     r(Δ句长, Δb4_char) = %+.3f" % pearson(ds, d))
    print("     r(Δ分句, Δb4_char) = %+.3f" % pearson(dc, d))

    if "--json" in sys.argv:
        out = {"n_pairs": n, "mean_diff": m, "sd": sd, "t": t, "verdict": verdict,
               "ci": [m - ci, m + ci], "k_positive": k,
               "pairs": [{"scene": "sc%d" % i, "name": SCENES[i],
                          "with_revisit": a, "without_revisit": b,
                          "delta_b4c": x}
                         for (i, a, b), x in zip(rows, d)],
               "r_dsent": pearson(ds, d), "r_dclause": pearson(dc, d)}
        p = R / "revisit_check.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
