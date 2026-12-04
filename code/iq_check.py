# -*- coding: utf-8 -*-
"""R344 判定：双边句长配额能不能"停住"。

预注册 `plans/207b`：
  C1 批均值 sent_mean ∈ [24, 27]
  C2 ≥45 字句数 批均值 ≥ 4
  C3 批均值 sent_p90 ∈ [40, 52]
  C4 护栏 clause_per_1000 ≤ 125 且 punct_dens ≤ .150
  C5 逐件 ≥4/6 件的 sent_mean ∈ [23, 28]

只收过 `path_check --arm A` 的件，剔除件点名打印。

用法：
  python -X utf8 code/iq_check.py [--json]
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

import _gen_v6_c2_check as g                      # noqa: E402
import metric_screen as M                         # noqa: E402
import path_check as P                            # noqa: E402
from clause_density import per_text                # noqa: E402
from metrics_v2 import hz, sents                  # noqa: E402

R = ROOT / "results"
ARM = "A"
C1_BAND = (24.0, 27.0)
C2_MIN = 4.0
C3_BAND = (40.0, 52.0)
C4_CLAUSE = 125.0
C4_PUNCT = 0.150
C5_BAND = (23.0, 28.0)
C5_MIN_N = 4


def metrics_of(t: str) -> dict:
    ss = sents(t)
    r = g.fn_report("x", t)
    return {
        "sent_mean": st.mean([hz(s) for s in ss]),
        "sent_p90": M._pctl([hz(s) for s in ss], 0.90),
        "n45": sum(1 for s in ss if hz(s) >= 45),
        "nsent": len(ss),
        "clause_per_1000": per_text(t)["clause_per_1000"],
        "punct_dens": r["punct_dens"],
        "cjk": r["cjk"],
    }


def load(arm: str) -> tuple[dict[int, dict], list]:
    ent = R / "gen_v9" / arm / "entities.json"
    g.ENT = json.loads(ent.read_text(encoding="utf-8"))
    out, dropped = {}, []
    for i in range(1, 7):
        p = R / "gen_v9" / arm / ("sc%d.md" % i)
        if not p.exists():
            dropped.append((i, "缺文件"))
            continue
        t = p.read_text(encoding="utf-8")
        res = P.check_one(p.name, t, ARM)
        if not res["pass"]:
            dropped.append((i, "；".join(res["fails"])[:64]))
            continue
        out[i] = metrics_of(t)
    return out, dropped


def ci(vals: list[float]) -> tuple[float, float]:
    n = len(vals)
    if n < 2:
        return (float("nan"), float("nan"))
    m, sd = st.mean(vals), st.pstdev(vals)
    h = 1.96 * sd / math.sqrt(n)
    return (m - h, m + h)


def main() -> int:
    iq, drop = load("iq")
    qa, qdrop = load("q")

    print("iq 臂合格 %d 件" % len(iq), ("；剔除：" + str(drop)) if drop else "")
    print("q  臂合格 %d 件" % len(qa))
    if not iq:
        print("\n**没有合格件，无法判定。**")
        return 1

    print("\n%-6s %8s %8s %8s %8s %8s" % ("场景", "均长", "p90", "≥45句", "分句/千", "标点"))
    for i in sorted(iq):
        v = iq[i]
        print("sc%-4d %8.2f %8.2f %8d %8.1f %8.4f"
              % (i, v["sent_mean"], v["sent_p90"], v["n45"],
                 v["clause_per_1000"], v["punct_dens"]))

    sm = [v["sent_mean"] for v in iq.values()]
    p9 = [v["sent_p90"] for v in iq.values()]
    n4 = [v["n45"] for v in iq.values()]
    cl = [v["clause_per_1000"] for v in iq.values()]
    pu = [v["punct_dens"] for v in iq.values()]

    m_sm, m_p9, m_n4 = st.mean(sm), st.mean(p9), st.mean(n4)
    lo_sm, hi_sm = ci(sm)
    lo_p9, hi_p9 = ci(p9)
    in5 = [i for i in sorted(iq) if C5_BAND[0] <= iq[i]["sent_mean"] <= C5_BAND[1]]

    print("\n===== 批结果（n=%d）=====" % len(iq))
    print("sent_mean  均值 %.2f  95%%CI [%.2f, %.2f]  SD %.2f" % (m_sm, lo_sm, hi_sm, st.pstdev(sm)))
    print("sent_p90   均值 %.2f  95%%CI [%.2f, %.2f]  SD %.2f" % (m_p9, lo_p9, hi_p9, st.pstdev(p9)))
    print("≥45字句数  均值 %.2f" % m_n4)
    print("人类锚：均长 25.63 / p90 46.11 / ≥45句 6.0")
    print("对照：q 均长 %.2f / p90 %.2f / ≥45句 %.2f"
          % (st.mean([v["sent_mean"] for v in qa.values()]) if qa else float("nan"),
             st.mean([v["sent_p90"] for v in qa.values()]) if qa else float("nan"),
             st.mean([v["n45"] for v in qa.values()]) if qa else float("nan")))

    print("\n===== 判据 =====")
    c1 = C1_BAND[0] <= m_sm <= C1_BAND[1]
    c2 = m_n4 >= C2_MIN
    c3 = C3_BAND[0] <= m_p9 <= C3_BAND[1]
    c4 = st.mean(cl) <= C4_CLAUSE and st.mean(pu) <= C4_PUNCT
    c5 = len(in5) >= C5_MIN_N
    print("C1 均长 %.2f ∈ [%.0f,%.0f]：%s" % (m_sm, *C1_BAND, "✅" if c1 else "❌"))
    print("C2 ≥45句 %.2f ≥ %.0f：%s" % (m_n4, C2_MIN, "✅" if c2 else "❌"))
    print("C3 p90 %.2f ∈ [%.0f,%.0f]：%s" % (m_p9, *C3_BAND, "✅" if c3 else "❌"))
    print("C4 护栏 分句 %.1f≤%.0f 且 标点 %.4f≤%.3f：%s"
          % (st.mean(cl), C4_CLAUSE, st.mean(pu), C4_PUNCT, "✅" if c4 else "❌"))
    print("C5 逐件均长 ∈[%.0f,%.0f] 的件数 %d/%d ≥ %d：%s（%s）"
          % (*C5_BAND, len(in5), len(iq), C5_MIN_N, "✅" if c5 else "❌",
             ["sc%d" % i for i in in5]))

    print("\n===== 判定 =====")
    if c1 and c2 and c3 and c4 and c5:
        v = "双边配额能停住"
    elif c1 and c3 and not c5:
        v = "批内能停、单件不稳（只能报批级）"
    elif c3 and not c1:
        v = "与 lg 同病：双边照样被读成尽量写长"
    elif c1 and not c3:
        v = "模型为保均长放弃长句（配额互相打架）"
    elif not (c1 and c2):
        v = "均长与长句数不可兼得：可以同时满足这一假设作废"
    else:
        v = "部分达成（见上表）"
    print("**%s**" % v)

    if "--json" in sys.argv:
        p = R / "iq_check.json"
        p.write_text(json.dumps({
            "arm": "iq", "n": len(iq), "verdict": v,
            "sent_mean": m_sm, "sent_mean_ci": [lo_sm, hi_sm], "sent_mean_sd": st.pstdev(sm),
            "sent_p90": m_p9, "sent_p90_ci": [lo_p9, hi_p9],
            "n45": m_n4, "clause": st.mean(cl), "punct": st.mean(pu),
            "c1": c1, "c2": c2, "c3": c3, "c4": c4, "c5": c5,
            "c5_members": in5,
            "pieces": {str(k): v2 for k, v2 in iq.items()},
            "dropped": drop,
        }, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
