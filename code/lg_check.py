# -*- coding: utf-8 -*-
"""R342 判定：显式句长配额（≥5 句超 45 字）能不能补上长句尾巴。

预注册 `plans/205`：
  主判据 1  sent_p90 均值 ≥ 40.0（人类 46.1 / q 36.6 / 机器 30.7）
  主判据 2  ≥45 字句数均值 ≥ 4.0（人类 6.0 / q 0.7）
  护栏 3    clause_per_1000 ≤ 125
  护栏 4    punct_dens ≤ .150
  护栏 5    其余 4 个可靠指标位置相对 q 不回退 > .15

只收过 `path_check --arm A` 的件；不合格件剔除并在输出里点名。

用法：
  python -X utf8 code/lg_check.py [--json]
"""
from __future__ import annotations

import json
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
from metrics_v2 import b4, hz, sents               # noqa: E402

R = ROOT / "results"
ARM = "A"
GUARD = ["clause_per_1000", "punct_dens"]
REST = ["fw_per_clause", "sent_mean", "b4", "quote_per1k"]
P90_MIN, N45_MIN, CLAUSE_MAX, PUNCT_MAX, POS_MAX = 40.0, 4.0, 125.0, 0.150, 0.15


def metrics_of(t: str) -> dict:
    ss = sents(t)
    r = g.fn_report("x", t)
    return {
        "sent_p90": M._pctl([hz(s) for s in ss], 0.90),
        "n45": sum(1 for s in ss if hz(s) >= 45),
        "clause_per_1000": per_text(t)["clause_per_1000"],
        "punct_dens": r["punct_dens"],
        "fw_per_clause": r["fw_per_clause"],
        "sent_mean": r["sent_mean"],
        "quote_per1k": r["quote_per1k"],
        "b4": b4(t)["mean_gap"],
    }


def load(arm: str) -> dict[int, dict]:
    g.ENT = json.loads((R / "gen_v9" / arm / "entities.json").read_text(encoding="utf-8"))
    out: dict[int, dict] = {}
    dropped = []
    for i in range(1, 7):
        p = R / "gen_v9" / arm / ("sc%d.md" % i)
        if not p.exists():
            dropped.append((i, "缺文件"))
            continue
        t = p.read_text(encoding="utf-8")
        res = P.check_one(p.name, t, ARM)
        if not res["pass"]:
            dropped.append((i, "；".join(res["fails"])[:70]))
            continue
        out[i] = metrics_of(t)
    return out, dropped


def main() -> int:
    lg, lg_drop = load("lg")
    qa, qa_drop = load("q")

    print("lg 臂合格 %d 件" % len(lg), ("；剔除：" + str(lg_drop)) if lg_drop else "")
    print("q  臂合格 %d 件" % len(qa), ("；剔除：" + str(qa_drop)) if qa_drop else "")
    if not lg:
        print("\n**没有合格件，无法判定。**")
        return 1

    common = sorted(set(lg) & set(qa))
    print("\n配对场景：%s" % (["sc%d" % i for i in common] or "无（用 lg 单独均值）"))

    print("\n%-12s %8s %8s %8s" % ("场景", "q", "lg", "Δ"))
    for key, lab in (("sent_p90", "sent_p90"), ("n45", "≥45字句数")):
        print("-- %s --" % lab)
        for i in common or sorted(lg):
            a = qa.get(i, {}).get(key)
            b = lg[i][key]
            print("%-12s %8.2f %8.2f %+8.2f"
                  % ("sc%d" % i, a if a is not None else float("nan"), b,
                     (b - a) if a is not None else float("nan")))

    p90 = st.mean([v["sent_p90"] for v in lg.values()])
    n45 = st.mean([v["n45"] for v in lg.values()])
    cl = st.mean([v["clause_per_1000"] for v in lg.values()])
    pu = st.mean([v["punct_dens"] for v in lg.values()])

    print("\n===== 主判据 =====")
    c1 = p90 >= P90_MIN
    c2 = n45 >= N45_MIN
    print("1) sent_p90 均值 %.2f ≥ %.0f：%s（人类 46.1 / q %.2f）"
          % (p90, P90_MIN, "✅" if c1 else "❌",
             st.mean([v["sent_p90"] for v in qa.values()]) if qa else float("nan")))
    print("2) ≥45 字句数均值 %.2f ≥ %.0f：%s（人类 6.0 / q %.2f）"
          % (n45, N45_MIN, "✅" if c2 else "❌",
             st.mean([v["n45"] for v in qa.values()]) if qa else float("nan")))

    print("\n===== 护栏 =====")
    c3 = cl <= CLAUSE_MAX
    c4 = pu <= PUNCT_MAX
    print("3) clause_per_1000 %.1f ≤ %.0f：%s" % (cl, CLAUSE_MAX, "✅" if c3 else "❌"))
    print("4) punct_dens %.4f ≤ %.3f：%s" % (pu, PUNCT_MAX, "✅" if c4 else "❌"))

    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    H, Mc = {}, {}
    for name, fn, _ in M.METRICS:
        H[name] = st.mean([fn(d["text"]) for d in corp["human"]])
        Mc[name] = st.mean([fn(d["text"]) for d in corp["machine"]])
    fn_of = {name: fn for name, fn, _ in M.METRICS}

    ok5 = True
    print("5) 其余 4 个可靠指标位置相对 q 的回退：")
    for n in REST:
        f = fn_of[n]
        pq = (st.mean([f((R / "gen_v9" / "q" / ("sc%d.md" % i)).read_text(encoding="utf-8"))
                       for i in common]) - H[n]) / (Mc[n] - H[n]) if common else 0.0
        pl = (st.mean([lg[i][n] for i in common]) - H[n]) / (Mc[n] - H[n]) if common else 0.0
        dw = abs(pl) - abs(pq)
        bad = dw > POS_MAX
        ok5 = ok5 and not bad
        print("   %-16s q %.3f → lg %.3f  |位置| 变化 %+.3f  %s"
              % (n, pq, pl, dw, "❌" if bad else "✅"))

    print("\n===== 判定 =====")
    if c1 and c2 and c3 and c4 and ok5:
        v = "长句尾巴可以用显式句长配额补上"
    elif c1 and c2:
        v = "可以补，但要拿别的维度换（不划算）"
    elif c2 and not c1:
        v = "句数配额有效但没拉动分位数（阈值设错）"
    elif not c2:
        v = "模型不听句长指令"
    else:
        v = "仍不可判"
    print("**%s**" % v)

    if "--json" in sys.argv:
        p = R / "lg_check.json"
        p.write_text(json.dumps({"lg": {str(k): v for k, v in lg.items()},
                                 "q": {str(k): v for k, v in qa.items()},
                                 "verdict": v, "p90": p90, "n45": n45,
                                 "clause": cl, "punct": pu,
                                 "dropped": lg_drop}, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
