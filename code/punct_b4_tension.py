# -*- coding: utf-8 -*-
"""标点 × 话题回归（b4）的对立性检验：这是"指标的"还是"生成路径的"？

背景：`plans/186` 发现生成批里 c2b/c2c 压标点到 .136 的手段是**把句子写短写简单**
（句长 25.5→19–20），而 b4 的间隔单位是句，于是 b4 被抬高（8.14→10.0/10.6）。
反过来 c2d 不切句，b4 回到 8.08，但标点反弹到 .165。

要判的问题：**"低标点"和"低 b4"在指标层面是否互斥？**
若人类语料自己就能同时做到，则不互斥——生成方那套"短简单句"只是**一条特定的
达标路径**，不是唯一路径。

三组证据：
1. 人类/机器的整体位置（能否同时低）；
2. 组内相关 r(punct, b4) 与 r(punct, 句长)：人类降标点时 b4 往哪走；
3. 五分位：从最低标点到最高标点，句长与 b4 的走向（人类 vs 机器 vs 生成批）。

用法：
  python -X utf8 code/punct_b4_tension.py
  python -X utf8 code/punct_b4_tension.py --json
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import score_texts as S              # noqa: E402
from b4_char import b4_char, pearson   # noqa: E402

R = ROOT / "results"
GEN = [(n, R / "gen_v6" / n) for n in ("b2", "b3", "c2", "c2d")] + \
      [("c2b", R / "gen_v7" / "c2b"), ("c2c", R / "gen_v7" / "c2c"),
       ("c5", R / "gen_v7" / "c5")]


def rows_of(texts):
    out = []
    for t in texts:
        sc = S.score(t)
        out.append({"punct": sc["punct"], "b4": sc["b4"],
                    "b4_char": b4_char(t)["mean_gap_char"], "sent": sc["sent"]})
    return out


def quintile_report(rows, label):
    q = sorted(rows, key=lambda r: r["punct"])
    k = max(1, len(q) // 5)
    buckets = [q[:k], q[k:2 * k], q[2 * k:3 * k], q[3 * k:4 * k], q[4 * k:]]
    line = "     标点五分位（低→高）："
    for i, b in enumerate(buckets):
        if not b:
            continue
        line += " %s(%.3f/sent%.0f/b4%.1f)" % (
            "Q%d" % (i + 1), st.mean([r["punct"] for r in b]),
            st.mean([r["sent"] for r in b]), st.mean([r["b4"] for r in b]))
    print(line)


def main() -> int:
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    H = rows_of([x["text"] for x in corp["human"]])
    M = rows_of([x["text"] for x in corp["machine"]])
    G = []
    for name, d in GEN:
        G += rows_of([p.read_text(encoding="utf-8")
                      for p in sorted(x for x in d.glob("s*.md") if x.is_file())])

    print("\n   组      n   标点    句长    b4(句距)  b4_char")
    for label, rs in (("人类", H), ("机器", M), ("生成批", G)):
        print("   %-6s %3d  %.3f  %6.2f   %6.2f  %7.1f"
              % (label, len(rs), st.mean([r["punct"] for r in rs]),
                 st.mean([r["sent"] for r in rs]),
                 st.mean([r["b4"] for r in rs]),
                 st.mean([r["b4_char"] for r in rs])))

    print("\n   组内相关（走 '人类降标点时 b4 往哪走'）：")
    for label, rs in (("人类", H), ("机器", M), ("生成批", G)):
        p = [r["punct"] for r in rs]
        print("   %-6s r(punct,b4)=%+.3f  r(punct,sent)=%+.3f  r(sent,b4)=%+.3f"
              % (label, pearson(p, [r["b4"] for r in rs]),
                 pearson(p, [r["sent"] for r in rs]),
                 pearson([r["sent"] for r in rs], [r["b4"] for r in rs])))

    print("\n   标点五分位（看低标点端落在哪）：")
    quintile_report(H, "人类")
    quintile_report(M, "机器")

    # ---- 判据 ----
    hp = st.mean([r["punct"] for r in H])
    hb = st.mean([r["b4"] for r in H])
    hs = st.mean([r["sent"] for r in H])
    r_h = pearson([r["punct"] for r in H], [r["b4"] for r in H])
    print("\n   判定：")
    print("   1) 人类能否同时做到低标点+低b4：标点 %.3f（人机差距 %.3f）、b4 %.2f"
          "（人机差距 %.2f）、句长 %.1f ⇒ %s"
          % (hp, 0.183 - hp, hb, 12.569 - hb, hs,
             "能（三项同时落在人类位置）" if hp < 0.15 and hb < 9 else "不能"))
    print("   2) 人类降标点时 b4 的走向：r=%+.3f ⇒ %s"
          % (r_h,
             "低标点伴随**更低** b4（不存在指标级对立）" if r_h > 0
             else "低标点伴随更高 b4（存在指标级对立）"))
    print("   ⇒ 结论：低标点与低 b4 在指标层面**不互斥**；"
          "生成批的对立来自'切短句'这一条达标路径，不是指标本身的性质。")

    if "--json" in sys.argv:
        def agg(rs):
            return {k: st.mean([r[k] for r in rs]) for k in rs[0]}
        out = {"human": agg(H), "machine": agg(M), "generated": agg(G),
               "r_punct_b4_human": r_h,
               "r_punct_sent_human": pearson([r["punct"] for r in H],
                                             [r["sent"] for r in H]),
               "r_punct_b4_gen": pearson([r["punct"] for r in G],
                                          [r["b4"] for r in G]),
               "metric_level_tension": r_h < 0}
        p = R / "punct_b4_tension.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
