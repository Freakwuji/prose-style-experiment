# -*- coding: utf-8 -*-
"""`plans/942`：**版式配对后的判官判别力**（两侧统一压平为单段，再做 2AFC）。

与 `qa_judge929` 的唯一差别：**两侧文本先压平（删除全部换行）**，其余任务、模板、
`temperature=0`、双序、模型集全部沿用 ⇒ 与旧批 high 档（glm acc=1.000）可比。

用法：
    python -X utf8 code/qa_judge_lay942.py --dry
    python -X utf8 code/qa_judge_lay942.py --workers 2
    python -X utf8 code/qa_judge_lay942.py --report
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD                       # noqa: E402
from qa_banscrub import scrub                  # noqa: E402
from qa_judge929 import call, pick, wilson, ASK  # noqa: E402

AD.CAP[0] = 60
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qa_judge_lay942.json"
MODELS = ["glm", "qwen-flash"]
TAG = "a_m2_p1m2"          # 旧批 high 档（4.293 那一格）
PAIRS = 12
REPEATS = 1


def flat(t: str) -> str:
    """版式配对：删除全部换行与行首缩进 ⇒ 两侧都是**一个段落**。"""
    return re.sub(r"[\r\n\u3000 \t]+", "", t).strip()


def build():
    rnd = random.Random(942)
    humans = sorted(glob.glob(str(POOL / "a_human_pub_3a" / "*.md")))
    machines = sorted(p for p in glob.glob(str(POOL / TAG / "m*.md")) if "_r2" not in p)[:PAIRS]
    mapping, tasks = {}, []
    hi = 0
    for i, mf in enumerate(machines, 1):
        pid = "L%02d" % i
        ht = flat(Path(humans[hi % len(humans)]).read_text(encoding="utf-8-sig").strip())
        hi += 1
        mt = AD.pipe(Path(mf).read_text(encoding="utf-8-sig").strip())
        mt = flat(scrub(mt)[0])
        flip = rnd.random() < 0.5
        a, b = (mt, ht) if flip else (ht, mt)
        mapping[pid] = dict(tier="high", human_side=("B" if flip else "A"),
                            len_a=len(re.findall(r"[\u4e00-\u9fff]", a)),
                            len_b=len(re.findall(r"[\u4e00-\u9fff]", b)),
                            nl_a=a.count("\n"), nl_b=b.count("\n"))
        for model in MODELS:
            for order in ("AB", "BA"):
                for rep in range(REPEATS):
                    x, y = (a, b) if order == "AB" else (b, a)
                    tasks.append(dict(pid=pid, model=model, order=order, rep=rep, user=ASK % (x, y)))
    return mapping, tasks


def report(mapping, recs):
    per = {}
    for r in recs:
        if r["answer"] in ("A", "B"):
            per.setdefault((r["model"], r["pid"], r["order"]), []).append(r["side_ab"])
    summ, out = {}, []
    for model in MODELS:
        k = n = 0
        pk = pn = 0                      # 按对聚合
        same = tt = 0
        for pid, mp in mapping.items():
            v = []
            for order in ("AB", "BA"):
                s = per.get((model, pid, order), [])
                v += s
                for x in s:
                    n += 1
                    k += (x == mp["human_side"])
            if len(v) >= 2:
                tt += 1
                same += (len(set(v)) == 1)
                hit = sum(1 for x in v if x == mp["human_side"])
                pn += 1
                pk += (hit >= len(v) / 2.0)
        empt = sum(1 for r in recs if r["model"] == model and r["answer"] == "?")
        tot = sum(1 for r in recs if r["model"] == model)
        acc = k / n if n else 0.0
        ci = wilson(k, n)
        verdict = ("仍有超越排版的判别力" if ci[0] > 50.0 else
                   ("系统性反向（不得翻转）" if ci[1] < 50.0 else "未能证明"))
        summ[model] = dict(acc=round(acc, 3), k=k, n=n, ci=ci, pair_acc=[pk, pn],
                           self_agree=[same, tt], empty=[empt, tot],
                           empty_pct=round(100.0 * empt / max(tot, 1), 1), q5=verdict)
        print("%-11s acc=%.3f (%d/%d) Wilson CI %.1f–%.1f ｜ 按对 %d/%d ｜ 自一致 %d/%d ｜ 空返回 %d/%d（%.1f%%）⇒ **%s**"
              % (model, acc, k, n, ci[0], ci[1], pk, pn, same, tt, empt, tot,
                 100.0 * empt / max(tot, 1), verdict))
    print("\nQ2 与旧批同档之差：glm |1.000 − %.3f| = %.3f ⇒ %s" %
          (summ["glm"]["acc"], abs(1.0 - summ["glm"]["acc"]),
           "成立（旧高分主要靠排版）" if abs(1.0 - summ["glm"]["acc"]) >= 0.20 else "不成立"))
    for model in MODELS:
        s = summ[model]
        print("Q3 %-11s 自一致 %d/12 ⇒ %s ｜ Q4 空返回 %.1f%% ⇒ %s" %
              (model, s["self_agree"][0], "成立" if s["self_agree"][0] >= 8 else "**不成立（读数不可用）**",
               s["empty_pct"], "成立" if s["empty_pct"] <= 10.0 else "**不成立**"))
    nl = set()
    for mp in mapping.values():
        nl.add((mp["nl_a"], mp["nl_b"]))
    print("版式核对：所有对两侧换行数集合 = %s ⇒ %s" %
          (sorted(nl), "两侧均无换行（版式已配对）" if nl == {(0, 0)} else "**存在未压平**"))
    OUT.write_text(json.dumps({"mapping": mapping, "records": recs, "summary": summ,
                               "tag": TAG, "pairs": PAIRS}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("→", OUT.relative_to(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if a.report:
        d = json.loads(OUT.read_text(encoding="utf-8"))
        report(d["mapping"], d["records"])
        return
    mapping, tasks = build()
    print("对 %d、任务 %d（%s）＝%d calls 预算" % (len(mapping), len(tasks), "+".join(MODELS), len(tasks)), flush=True)
    if a.dry:
        for k, v in list(mapping.items())[:3]:
            print(" ", k, v)
        return

    def work(t):
        txt, err = call(t["model"], t["user"])
        ans = pick(txt)
        side = ans
        if t["order"] == "BA" and ans in ("A", "B"):
            side = "B" if ans == "A" else "A"
        return dict(pid=t["pid"], model=t["model"], order=t["order"], rep=t["rep"],
                    answer=ans, side_ab=side, raw=(txt or "")[-200:], err=err)

    recs, done = [], 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for fu in as_completed([ex.submit(work, t) for t in tasks]):
            recs.append(fu.result())
            done += 1
            if done % 12 == 0:
                print("  %d/%d" % (done, len(tasks)), flush=True)
    recs.sort(key=lambda r: (r["model"], r["pid"], r["order"], r["rep"]))
    report(mapping, recs)


if __name__ == "__main__":
    main()
