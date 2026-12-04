# -*- coding: utf-8 -*-
"""R346 判定：三点配额能不能造出"又短又长"的句长分布。

预注册 `plans/207e`：
  C1 sent_sd        ≥ 14.0   （人类 16.67）
  C2 long40_share   ≥ .15    （人类 .175）
  C3 short15_share  ≥ .27    （人类 .317）
  C4 sent_mean ∈ [23, 28]    （护栏，人类 25.63）
  C5 clause_per_1000 ≤ 125 且 punct_dens ≤ .150（护栏）

臂 `sd` = 以 `q` 同场景文本为基底的结构改写（其他量被钉住，只动句长分布）。
同时打印 `q` 的同名指标以便配对阅读。

用法：
  python -X utf8 code/sd_check.py [--json]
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
import path_check as P                            # noqa: E402
from clause_density import per_text                # noqa: E402
from metrics_v2 import hz, sents                  # noqa: E402

R = ROOT / "results"
HUMAN = {"sent_sd": 16.671, "long40_share": .175, "short15_share": .317,
         "sent_mean": 25.630, "clause_per_1000": 101.339, "punct_dens": .128}
C1_MIN, C2_MIN, C3_MIN = 14.0, .15, .27
C4_BAND = (23.0, 28.0)
C5_CLAUSE, C5_PUNCT = 125.0, .150


def metrics_of(t: str) -> dict:
    L = [hz(s) for s in sents(t)]
    r = g.fn_report("x", t)
    m = st.mean(L)
    return {
        "n": len(L),
        "sent_mean": m,
        "sent_sd": st.pstdev(L) if len(L) > 1 else 0.0,
        "long40_share": sum(1 for x in L if x >= 40) / len(L),
        "short15_share": sum(1 for x in L if x <= 15) / len(L),
        "n45": sum(1 for x in L if x >= 45),
        "clause_per_1000": per_text(t)["clause_per_1000"],
        "punct_dens": r["punct_dens"],
        "cjk": r["cjk"],
        "paras": r["paras"],
    }


def load(arm: str, gated: bool = True) -> tuple[dict[int, dict], list]:
    ent = R / "gen_v9" / arm / "entities.json"
    if ent.exists():
        g.ENT = json.loads(ent.read_text(encoding="utf-8"))
    out, dropped = {}, []
    for i in range(1, 7):
        p = R / "gen_v9" / arm / ("sc%d.md" % i)
        if not p.exists():
            dropped.append((i, "缺文件"))
            continue
        t = p.read_text(encoding="utf-8")
        if gated:
            res = P.check_one(p.name, t, "A")
            if not res["pass"]:
                dropped.append((i, "；".join(res["fails"])[:70]))
                continue
        out[i] = metrics_of(t)
    return out, dropped


def ci(v: list[float]) -> tuple[float, float]:
    if len(v) < 2:
        return (float("nan"), float("nan"))
    h = 1.96 * st.pstdev(v) / math.sqrt(len(v))
    return (st.mean(v) - h, st.mean(v) + h)


def main() -> int:
    sd, drop = load("sd")
    qa, _ = load("q", gated=False)
    print("sd 臂 %d 件" % len(sd), ("；剔除：" + str(drop)) if drop else "")
    if not sd:
        print("\n**没有合格件，无法判定。**")
        return 1

    print("\n%-6s %6s %4s %5s %8s %8s %8s %8s %7s %8s"
          % ("场景", "汉字", "段", "句数", "均长", "SD", "≥40占比", "≤15占比", "45+句", "分句/千"))
    for i in sorted(sd):
        v = sd[i]
        print("sc%-4d %6d %4d %5d %8.2f %8.2f %8.3f %8.3f %7d %8.1f"
              % (i, v["cjk"], v["paras"], v["n"], v["sent_mean"], v["sent_sd"],
                 v["long40_share"], v["short15_share"], v["n45"], v["clause_per_1000"]))

    def agg(d, k):
        return st.mean([v[k] for v in d.values()])

    keys = ["sent_sd", "long40_share", "short15_share", "sent_mean",
            "clause_per_1000", "punct_dens"]
    print("\n%-14s %10s %10s %10s %9s" % ("指标", "sd臂", "q臂", "人类", "sd 95%CI"))
    for k in keys:
        lo, hi = ci([v[k] for v in sd.values()])
        print("%-14s %10.3f %10.3f %10.3f   [%.3f, %.3f]"
              % (k, agg(sd, k), agg(qa, k) if qa else float("nan"), HUMAN[k], lo, hi))

    c1 = agg(sd, "sent_sd") >= C1_MIN
    c2 = agg(sd, "long40_share") >= C2_MIN
    c3 = agg(sd, "short15_share") >= C3_MIN
    c4 = C4_BAND[0] <= agg(sd, "sent_mean") <= C4_BAND[1]
    c5 = agg(sd, "clause_per_1000") <= C5_CLAUSE and agg(sd, "punct_dens") <= C5_PUNCT

    print("\n===== 判据 =====")
    print("C1 sent_sd %.2f ≥ %.0f：%s" % (agg(sd, "sent_sd"), C1_MIN, "✅" if c1 else "❌"))
    print("C2 ≥40占比 %.3f ≥ %.2f：%s" % (agg(sd, "long40_share"), C2_MIN, "✅" if c2 else "❌"))
    print("C3 ≤15占比 %.3f ≥ %.2f：%s" % (agg(sd, "short15_share"), C3_MIN, "✅" if c3 else "❌"))
    print("C4 均长 %.2f ∈ [%.0f,%.0f]：%s" % (agg(sd, "sent_mean"), *C4_BAND, "✅" if c4 else "❌"))
    print("C5 护栏 分句 %.1f≤%.0f 且 标点 %.4f≤%.3f：%s"
          % (agg(sd, "clause_per_1000"), C5_CLAUSE,
             agg(sd, "punct_dens"), C5_PUNCT, "✅" if c5 else "❌"))

    print("\n===== 判定 =====")
    if c1 and c2 and c3 and c4 and c5:
        v = "离散度可被计数配额改变（首次做出接近人类的句长分布）"
    elif not c1 and (c2 or c3):
        v = "能造单边、造不出双峰（形状半可调）"
    elif not (c2 or c3):
        v = "位置可调、形状不可调（负结论，按预注册 §五-2 不再换配方）"
    elif c1 and not c5:
        v = "形状对了但标点/分句崩（改形状与保标点不能两全）"
    else:
        v = "部分达成（见上表）"
    print("**%s**" % v)

    if "--json" in sys.argv:
        p = R / "sd_check.json"
        p.write_text(json.dumps({
            "arm": "sd", "n": len(sd), "verdict": v,
            "agg": {k: agg(sd, k) for k in keys},
            "q": {k: agg(qa, k) for k in keys} if qa else {},
            "human": HUMAN,
            "c1": c1, "c2": c2, "c3": c3, "c4": c4, "c5": c5,
            "pieces": {str(k): v2 for k, v2 in sd.items()},
            "dropped": drop,
        }, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
