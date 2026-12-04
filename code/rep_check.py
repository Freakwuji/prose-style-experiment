# -*- coding: utf-8 -*-
"""R337 判定：b4_char 的阳性对照（plans/198 预注册）。

设计：results/gen_v9/nq（对照）↔ results/gen_v9/rep（直接命令压缩重复间距），
同 6 场景、同硬配额、同一份回访表；rep 臂只多一条"把指定 8 个两字实词反复用在很近的位置"。

主判据（plans/198 §二，n=6，临界 |t|=2.57，方向预判 rep 更低）：
  rep − nq <= -19 且 t < -2.57  → 阳性对照成立（指标能响应对它自己的直接指令）
  rep − nq >  -19               → 阳性对照失败
  其余                          → 仍不可判

另报：
  副1 6 对符号一致性
  副2 指令执行度（词频与句距，见 code/rep_exec_check.py）—— 排除"模型没执行"
  副3 剂量-反应：执行度越好（句距越短）的篇，b4_char 是否降得越多
  副4 与人类/机器参照（人类 190.3、机器 215.2）的位置

用法：
  python -X utf8 code/rep_check.py [--json]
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

import _gen_v6_c2_check as g                    # noqa: E402
from b4_char import b4_char, pearson            # noqa: E402
from metrics_v2 import sents                    # noqa: E402
from rep_exec_check import TARGETS, check       # noqa: E402

R = ROOT / "results"
SCENES = {1: "洗衣店", 2: "修鞋摊", 3: "废品站", 4: "后厨", 5: "充电棚", 6: "快递柜"}
CRIT_T5 = 2.57
THRESH = 19.0
HUMAN, MACHINE = 190.3, 215.2


def one(p: Path) -> dict:
    t = p.read_text(encoding="utf-8")
    r = g.fn_report(p.name, t)
    return {"b4_char": b4_char(t)["mean_gap_char"], "sent": r["sent_mean"],
            "punct": r["punct_dens"], "sents": len(sents(t))}


def main() -> int:
    rows = []
    for i in sorted(SCENES):
        a = R / "gen_v9" / "nq" / ("sc%d.md" % i)
        b = R / "gen_v9" / "rep" / ("sc%d.md" % i)
        if a.exists() and b.exists():
            ex = check(b, TARGETS["sc%d" % i])
            rows.append((i, one(a), one(b), ex))
    if len(rows) < 3:
        print("配对不足：%d" % len(rows))
        return 1

    print("\n   %-12s %8s %8s %8s   %6s %8s %8s"
          % ("场景", "对照 nq", "rep", "Δb4c", "Δ句长", "词≥5次", "句距≤4"))
    d, ds, exec_score = [], [], []
    for i, a, b, ex in rows:
        x = b["b4_char"] - a["b4_char"]
        d.append(x)
        ds.append(b["sent"] - a["sent"])
        exec_score.append(ex["gram_gap_le4"])
        print("   sc%d %-8s %8.1f %8.1f %+8.1f   %+6.2f %6d/%d %6d/%d"
              % (i, SCENES[i], a["b4_char"], b["b4_char"], x,
                 b["sent"] - a["sent"], ex["gram_hits_ge5"], ex["n_grams"],
                 ex["gram_gap_le4"], ex["n_grams"]))

    n = len(d)
    m, sd = st.mean(d), st.stdev(d)
    se = sd / math.sqrt(n)
    t = m / se
    k = sum(1 for x in d if x < 0)
    ci = CRIT_T5 * se
    print("\n   ── 主判据（plans/198 §二，n=%d 对，临界 |t|=%.2f）──" % (n, CRIT_T5))
    print("   rep − nq = %+.1f  SD %.1f  SE %.1f  t=%+.2f" % (m, sd, se, t))
    print("   95%% CI = [%+.1f, %+.1f]   同向为负 %d/%d" % (m - ci, m + ci, k, n))
    if m <= -THRESH and t < -CRIT_T5:
        verdict = "阳性对照成立"
    elif m > -THRESH:
        verdict = "阳性对照失败"
    else:
        verdict = "仍不可判"
    print("   判定：**%s**" % verdict)

    print("\n   ── 副2 指令执行度（排除 模型没执行 ）──")
    tot5 = sum(ex["gram_hits_ge5"] for _, _, _, ex in rows)
    totg = sum(ex["gram_gap_le4"] for _, _, _, ex in rows)
    totn = sum(ex["n_grams"] for _, _, _, ex in rows)
    print("   词组出现 ≥5 次：%d/%d   词距 ≤4 句：%d/%d"
          % (tot5, totn, totg, totn))

    print("\n   ── 副3 剂量-反应（执行度 vs 降幅）──")
    r1 = pearson(exec_score, d)
    print("   每篇 词距≤4 的达标个数 %s" % [x for x in exec_score])
    print("   对应 Δb4_char       %s" % ["%+.1f" % x for x in d])
    print("   r(执行度, Δb4_char) = %+.3f（n=%d，仅描述）" % (r1, n))

    print("\n   ── 副4 位置：人类 %.1f / 机器 %.1f ──" % (HUMAN, MACHINE))
    nb = st.mean([a["b4_char"] for _, a, _, _ in rows])
    rb = st.mean([b["b4_char"] for _, _, b, _ in rows])
    print("   对照 nq %.1f → rep %.1f" % (nb, rb))
    print("   rep 距人类 %+.1f，距机器 %+.1f ⇒ %s"
          % (rb - HUMAN, rb - MACHINE,
             "穿到人类以下（过冲）" if rb < HUMAN else "仍在人类之上"))
    below = sum(1 for _, _, b, _ in rows if b["b4_char"] < HUMAN)
    print("   6 篇里 %d 篇的 b4_char 低于人类均值 %.1f" % (below, HUMAN))

    if "--json" in sys.argv:
        out = {"n_pairs": n, "mean_diff": m, "sd": sd, "t": t, "verdict": verdict,
               "ci": [m - ci, m + ci], "k_negative": k,
               "exec_ge5": "%d/%d" % (tot5, totn),
               "exec_gap_le4": "%d/%d" % (totg, totn),
               "r_exec_delta": r1,
               "pairs": [{"scene": "sc%d" % i, "name": SCENES[i], "control": a,
                          "rep": b, "delta_b4c": x,
                          "exec_gap_le4": ex["gram_gap_le4"]}
                         for (i, a, b, ex), x in zip(rows, d)],
               "mean_rep": rb, "mean_control": nb, "below_human": below}
        p = R / "rep_check.json"
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
