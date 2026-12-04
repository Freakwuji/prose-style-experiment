# -*- coding: utf-8 -*-
"""R334 判定：标点配额对 b4_char 的效应是否复现（plans/193 预注册）。

主判据（写死在 plans/193 §四）：
  合并旧 4 对 + 新 6 对 = 10 对，配对 t 检验：
    均值差 >= +19 且 t > 2.26  → 确证
    均值差 < +19                → 推翻
    其余                        → 仍不可判

同时报三条副判据与一个归因检验：
  副1 新 6 对的符号一致性
  副2 q 臂 punct 是否真的 <=0.140（能力问题 vs 付费问题）
  副3 q 臂 句长/分句 相对 nq 臂的变化（机制链）

归因检验（.plan/194 的核心）：
  两批 q 臂的提示词不同——
    pathA（旧）：'标点密度必须 ≤0.140，并且只能靠"把句子写长、减少句子之间的断开"来达到'
    gen_v9（新）：只要求压低标点，手法只说'合并相邻分句、减少逗号'，未要求把句子写长
  若 Δ句长 与 Δb4_char 在该样本内高度相关，则旧效应应归因于'写长句'这个方法指令，
  而不是配额本身。用 r(Δ句长, Δb4_char) 与两条回归斜率分别报。

用法：
  python -X utf8 code/punct_quota_verdict.py
  python -X utf8 code/punct_quota_verdict.py --json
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
OLD = [("s1 早点摊", "gen_v8/rvshort", "gen_v8/pathA"),
       ("s2 修车铺", "gen_v8/rvshort", "gen_v8/pathA"),
       ("s3 医院",   "gen_v8/rvshort", "gen_v8/pathA"),
       ("s4 楼道",   "gen_v8/rvshort", "gen_v8/pathA")]
NEW_SCENES = ("sc1", "sc2", "sc3", "sc4", "sc5", "sc6")
CRIT_T9 = 2.26      # t(.05, df=9) 双侧
THRESH = 19.0       # plans/193 §四：>= 跨篇 SD 才算可判


def one(path: Path) -> dict:
    t = path.read_text(encoding="utf-8")
    r = g.fn_report(path.name, t)
    cd = per_text(t)
    return {"b4_char": b4_char(t)["mean_gap_char"], "sent": r["sent_mean"],
            "punct": r["punct_dens"], "clause": cd["clause_per_1000"],
            "cjk": r["cjk"]}


def main() -> int:
    pairs = []
    # 旧四对：rvshort/sN.md ↔ pathA/sN.md
    for i, (tag, da, db) in enumerate(OLD, 1):
        a, b = R / da / ("s%d.md" % i), R / db / ("s%d.md" % i)
        if a.exists() and b.exists():
            pairs.append(("old", tag, one(a), one(b)))
    # 新六对：nq/scN.md ↔ q/scN.md
    for sc in NEW_SCENES:
        a, b = R / "gen_v9" / "nq" / (sc + ".md"), R / "gen_v9" / "q" / (sc + ".md")
        if a.exists() and b.exists():
            pairs.append(("new", sc, one(a), one(b)))

    print("\n   %-4s %-10s %8s %8s %8s   %6s %6s %6s"
          % ("批", "场景", "b4c 无", "b4c 有", "Δb4c", "Δ句长", "Δ分句", "punct有"))
    dsent, dclause, db4 = [], [], []
    for kind, tag, a, b in pairs:
        d = b["b4_char"] - a["b4_char"]
        db4.append(d)
        dsent.append(b["sent"] - a["sent"])
        dclause.append(b["clause"] - a["clause"])
        print("   %-4s %-10s %8.1f %8.1f %+8.1f   %+6.1f %+6.1f %6.3f"
              % ("旧" if kind == "old" else "新", tag,
                 a["b4_char"], b["b4_char"], d,
                 b["sent"] - a["sent"], b["clause"] - a["clause"], b["punct"]))

    n = len(db4)
    m, sd = st.mean(db4), st.stdev(db4)
    se = sd / math.sqrt(n)
    t = m / se
    print("\n   ── 主判据（plans/193 §四，n=%d 对）──" % n)
    print("   配对均值差 %+.1f  SD %.1f  SE %.1f  t=%+.2f（临界 %.2f）" % (m, sd, se, t, CRIT_T9))
    if m >= THRESH and abs(t) > CRIT_T9:
        verdict, why = "确证", "均值差 >= %.0f 且 t 过临界" % THRESH
    elif m < THRESH:
        verdict, why = "推翻", "均值差 %.1f < 阈值 %.0f" % (m, THRESH)
    else:
        verdict, why = "仍不可判", "均值差达标但 t 未过临界"
    print("   判定：**%s**（%s）" % (verdict, why))

    news = [d for (k, _, _, _), d in zip(pairs, db4) if k == "new"]
    olds = [d for (k, _, _, _), d in zip(pairs, db4) if k == "old"]
    print("\n   ── 副1 分批看 ──")
    for tag, d in (("旧四对", olds), ("新六对", news)):
        if d:
            print("     %s n=%d 均值 %+.1f SD %.1f 同向为正 %d/%d"
                  % (tag, len(d), st.mean(d), st.stdev(d) if len(d) > 1 else 0,
                     sum(1 for x in d if x > 0), len(d)))
    oldm = st.mean(olds) if olds else float("nan")
    newm = st.mean(news) if news else float("nan")
    print("     新旧差 %+.1f 字 —— 若两批 q 臂提示词不同，这个差就是指令效应" % (newm - oldm))

    print("\n   ── 副2 配额是否真做到（能力 vs 付费）──")
    qb = [b for k, _, _, b in pairs]
    ok = sum(1 for b in qb if b["punct"] <= 0.1401)
    print("     q 臂 punct <=0.140：%d/%d 篇（均值 %.4f）⇒ %s"
          % (ok, len(qb), st.mean([b["punct"] for b in qb]),
             "配额可做到，效应不是能力问题" if ok == len(qb) else "有篇章未做到"))

    print("\n   ── 副3 归因：Δ句长 vs Δb4_char ──")
    r1 = pearson(dsent, db4)
    print("     r(Δ句长, Δb4_char) = %+.3f  (n=%d)" % (r1, n))
    print("     Δ句长 均值 %+.2f 字，Δ分句 均值 %+.1f/千字"
          % (st.mean(dsent), st.mean(dclause)))
    if abs(r1) > 0.6:
        print("     ⇒ Δb4_char 主要由**句长变化**驱动，而非配额本身；")
        print("      旧批 q 臂的提示词含'只能靠把句子写长来达到'，新批没有 ⇒ 旧 +%.1f 应归因于该方法指令。"
              % oldm)
    else:
        print("     ⇒ 句长变化不能解释 Δb4_char，机制未明。")

    if "--json" in sys.argv:
        out = {"n_pairs": n, "mean_diff": m, "sd": sd, "t": t, "verdict": verdict,
               "old_mean": oldm, "new_mean": newm,
               "pairs": [{"batch": k, "scene": tag,
                          "nq": a, "q": b, "delta_b4c": d}
                         for (k, tag, a, b), d in zip(pairs, db4)],
               "r_dsent_db4c": r1, "mean_dsent": st.mean(dsent),
               "mean_dclause": st.mean(dclause), "punct_ok": "%d/%d" % (ok, len(qb))}
        p = R / "punct_quota_verdict.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
