# -*- coding: utf-8 -*-
"""`plans/944`：**长度配对**后的判官判别力（在 942 的版式配对之上，把两侧截到同一汉字数）。

与 `qa_judge_lay942` 的唯一差别：每对两侧各截到 `L = min(汉字数)` 向下取整到 50 的倍数，
**在句末处切**；若切完 `|Δ| > 20` 则把 `L` 再降 50 重试（最多 3 次）。截断只发生在送入判官前。

用法：
    python -X utf8 code/qa_judge_len944.py --dry
    python -X utf8 code/qa_judge_len944.py --workers 2
    python -X utf8 code/qa_judge_len944.py --report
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
OUT = ROOT / "results" / "qa_judge_len944.json"
MODELS = ["glm", "qwen-flash"]
TAG = "a_m2_p1m2"
PAIRS = 12
SENT_END = "。！？…”"
ACC942 = {"glm": 0.958, "qwen-flash": 0.292}


def flat(t: str) -> str:
    return re.sub(r"[\r\n\u3000 \t]+", "", t).strip()


def cjk(t: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", t))


def sents(t: str):
    out, cur = [], ""
    for ch in t:
        cur += ch
        if ch in SENT_END:
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    return out


def cut_to(t: str, L: int) -> str:
    """在句末处切，使汉字数 ≤ L 且尽量接近 L；至少保留一句。"""
    acc = ""
    n = 0
    for sn in sents(t):
        k = cjk(sn)
        if n + k > L and n >= 25:
            break
        acc += sn
        n += k
    return acc.strip()


def match_len(a: str, b: str):
    """返回（截断后的 a, b, 用的 L）。"""
    L = (min(cjk(a), cjk(b)) // 50) * 50
    for _ in range(4):
        if L < 200:
            break
        xa, xb = cut_to(a, L), cut_to(b, L)
        if abs(cjk(xa) - cjk(xb)) <= 20:
            return xa, xb, L
        L -= 50
    xa, xb = cut_to(a, max(L, 200)), cut_to(b, max(L, 200))
    return xa, xb, L


def build():
    rnd = random.Random(942)            # 与 942 同种子 ⇒ 同一批对与同一左右安排
    humans = sorted(glob.glob(str(POOL / "a_human_pub_3a" / "*.md")))
    machines = sorted(p for p in glob.glob(str(POOL / TAG / "m*.md")) if "_r2" not in p)[:PAIRS]
    mapping, tasks = {}, []
    hi = 0
    for i, mf in enumerate(machines, 1):
        pid = "M%02d" % i
        ht = flat(Path(humans[hi % len(humans)]).read_text(encoding="utf-8-sig").strip())
        hi += 1
        mt = flat(scrub(AD.pipe(Path(mf).read_text(encoding="utf-8-sig").strip()))[0])
        a_raw, b_raw = (mt, ht) if rnd.random() < 0.5 else (ht, mt)
        a, b, L = match_len(a_raw, b_raw)
        mapping[pid] = dict(tier="high", L=L,
                            len_a=cjk(a), len_b=cjk(b), d=abs(cjk(a) - cjk(b)),
                            nl_a=a.count("\n"), nl_b=b.count("\n"),
                            human_side=("B" if a_raw == mt else "A"))
        for model in MODELS:
            for order in ("AB", "BA"):
                x, y = (a, b) if order == "AB" else (b, a)
                tasks.append(dict(pid=pid, model=model, order=order, rep=0, user=ASK % (x, y)))
    return mapping, tasks


def report(mapping, recs):
    bad = [(p, m["d"]) for p, m in mapping.items() if m["d"] > 20 or m["nl_a"] or m["nl_b"]]
    print("R0 配对核对：换行全 0 = %s；|Δ汉字| > 20 的对 = %s ⇒ %s" %
          (all(not m["nl_a"] and not m["nl_b"] for m in mapping.values()),
           bad if bad else "无", "有效" if not bad else "**本批作废重跑**"))
    print("   逐对 Δ：%s" % ", ".join("%s:%d/%d" % (p, mapping[p]["len_a"], mapping[p]["len_b"])
                                     for p in sorted(mapping)))
    per = {}
    for r in recs:
        if r["answer"] in ("A", "B"):
            per.setdefault((r["model"], r["pid"], r["order"]), []).append(r["side_ab"])
    summ = {}
    for model in MODELS:
        k = n = pk = pn = same = tt = 0
        for pid, mp in mapping.items():
            v = []
            for order in ("AB", "BA"):
                v += per.get((model, pid, order), [])
                for x in per.get((model, pid, order), []):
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
        verdict = ("与排版、长度双双无关 ⇒ 写入交付能力表" if ci[0] > 50.0 else
                   ("系统性反向（不得翻转）" if ci[1] < 50.0 else "未能证明：0.958 含长度线索"))
        summ[model] = dict(acc=round(acc, 3), k=k, n=n, ci=ci, pair_acc=[pk, pn],
                           self_agree=[same, tt], empty=[empt, tot],
                           empty_pct=round(100.0 * empt / max(tot, 1), 1),
                           d942=round(acc - ACC942[model], 3), r2=verdict)
        print("%-11s acc=%.3f (%d/%d) CI %.1f–%.1f ｜ 按对 %d/%d ｜ 自一致 %d/%d ｜ 空返回 %.1f%% ｜ 与 942 差 %+.3f ⇒ **%s**"
              % (model, acc, k, n, ci[0], ci[1], pk, pn, same, tt,
                 100.0 * empt / max(tot, 1), acc - ACC942[model], verdict))
    for model in MODELS:
        s = summ[model]
        print("R3 %-11s 自一致 %d/12 ⇒ %s ｜ R4 空返回 %.1f%% ⇒ %s ｜ R5 差 %.3f ⇒ %s" %
              (model, s["self_agree"][0], "成立" if s["self_agree"][0] >= 8 else "**不成立（读数不可用）**",
               s["empty_pct"], "成立" if s["empty_pct"] <= 10.0 else "**不成立**",
               abs(s["d942"]), "需单列长度线索贡献" if abs(s["d942"]) >= 0.10 else "无需单列"))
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
    print("对 %d、任务 %d ⇒ %d calls 预算" % (len(mapping), len(tasks), len(tasks)), flush=True)
    if a.dry:
        for k, v in sorted(mapping.items()):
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
