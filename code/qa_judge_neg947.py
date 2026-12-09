# -*- coding: utf-8 -*-
"""`plans/947`：**判官阴性对照**（人类 vs 人类、机器 vs 机器；只测位置偏好与指认自一致，无真值）。

与 `qa_judge_len944` 同一套版式与长度配平；只测 glm；24 对 × 2 序 = 48 calls。

用法：
    python -X utf8 code/qa_judge_neg947.py --dry
    python -X utf8 code/qa_judge_neg947.py --workers 2
    python -X utf8 code/qa_judge_neg947.py --report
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
from qa_judge_len944 import flat, cjk, cut_to   # noqa: E402

AD.CAP[0] = 60
POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qa_judge_neg947.json"
CELLS = ["a_mat2_p1", "a_m2_p1m2", "a_m2_p1m3", "a_mat2_p2", "a_m2_p2m2",
         "a_m2_p2m3", "a_mat2_p3", "a_m2_p3m2", "a_m2_p3m3"]
PAIRS = 12


def match_len(a: str, b: str):
    L = (min(cjk(a), cjk(b)) // 50) * 50
    for _ in range(4):
        if L < 200:
            break
        xa, xb = cut_to(a, L), cut_to(b, L)
        if abs(cjk(xa) - cjk(xb)) <= 20:
            return xa, xb, L
        L -= 50
    L = max(L, 200)
    return cut_to(a, L), cut_to(b, L), L


def build():
    rnd = random.Random(947)
    humans = sorted(glob.glob(str(POOL / "a_human_pub_3a" / "s1c*.md")))
    pairs = []
    # 对照 A：人类 vs 人类（索引距离 150 ⇒ 必然跨书，跨约 19 本）
    for i in range(PAIRS):
        fa, fb = humans[i * 3], humans[(i * 3 + 150) % len(humans)]
        pairs.append(("H", "H%02d" % (i + 1),
                      flat(Path(fa).read_text(encoding="utf-8-sig").strip()),
                      flat(Path(fb).read_text(encoding="utf-8-sig").strip()),
                      os.path.basename(fa), os.path.basename(fb)))
    # 对照 B：机器 vs 机器（跨格；两两取相邻格的第一篇可用稿）
    src = {}
    for tag in CELLS:
        fs = [p for p in sorted(glob.glob(str(POOL / tag / "m*.md")))
              if "_r2" not in p and "_lay" not in p and os.path.getsize(p) > 200]
        src[tag] = fs
    for i in range(PAIRS):
        ta, tb = CELLS[i % 9], CELLS[(i + 4) % 9]
        ka, kb = (i // 9) * 2, ((i // 9) * 2 + 1) % max(len(src[tb]), 1)
        fa = src[ta][ka % len(src[ta])]
        fb = src[tb][kb % len(src[tb])]
        ma = scrub(AD.pipe(Path(fa).read_text(encoding="utf-8-sig").strip()))[0]
        mb = scrub(AD.pipe(Path(fb).read_text(encoding="utf-8-sig").strip()))[0]
        pairs.append(("M", "M%02d" % (i + 1), flat(ma), flat(mb),
                      "%s/%s" % (ta, os.path.basename(fa)), "%s/%s" % (tb, os.path.basename(fb))))

    mapping, tasks = {}, []
    for kind, pid, a_raw, b_raw, na, nb in pairs:
        a, b, L = match_len(a_raw, b_raw)
        flip = rnd.random() < 0.5
        if flip:
            a, b = b, a
        mapping[pid] = dict(kind=kind, L=L, len_a=cjk(a), len_b=cjk(b),
                            d=abs(cjk(a) - cjk(b)), nl_a=a.count("\n"), nl_b=b.count("\n"),
                            name_a=(nb if flip else na), name_b=(na if flip else nb))
        for order in ("AB", "BA"):
            x, y = (a, b) if order == "AB" else (b, a)
            tasks.append(dict(pid=pid, order=order, user=ASK % (x, y)))
    return mapping, tasks


def report(mapping, recs):
    bad = [p for p, m in mapping.items() if m["d"] > 20 or m["nl_a"] or m["nl_b"]]
    print("N0 配对核对：换行全 0 = %s；|Δ|>20 的对 = %s ⇒ %s" %
          (all(not m["nl_a"] and not m["nl_b"] for m in mapping.values()),
           bad if bad else "无", "有效" if not bad else "**作废重跑**"))
    pos = sum(1 for r in recs if r["answer"] == "A")
    tot = sum(1 for r in recs if r["answer"] in ("A", "B"))
    ci = wilson(pos, tot)
    print("N1 位置偏好：选 A %d/%d = %.1f%%，Wilson CI %.1f–%.1f ⇒ %s" %
          (pos, tot, 100.0 * pos / max(tot, 1), ci[0], ci[1],
           "通过（CI 含 50%）" if ci[0] <= 50.0 <= ci[1] else "**不通过：有位置偏好**"))
    agree = {}
    for kind in ("H", "M"):
        same = tt = same_content = 0
        for pid, mp in mapping.items():
            if mp["kind"] != kind:
                continue
            v = [r["chosen"] for r in recs if r["pid"] == pid and r["chosen"]]
            # 修正：内容侧须按呈现顺序翻转（answer 是字母，BA 序下 A 指向 name_b）
            cv = []
            for r in recs:
                if r["pid"] != pid or r["answer"] not in ("A", "B"):
                    continue
                first = (r["answer"] == "A")
                swap = (r["order"] == "BA")
                cv.append(mp["name_b"] if (first ^ swap) else mp["name_a"])
            if len(v) >= 2:
                tt += 1
                same += (len(set(v)) == 1)          # 字母一致（=位置决定论指标）
                same_content += (len(set(cv)) == 1)  # 内容一致（翻转校正后）
        agree[kind] = (same, tt, same_content)
        print("N%d（%s）：字母一致 %d/%d（位置决定论指标）｜ **内容一致（翻转校正）%d/%d**"
              " ⇒ %s" % (3 if kind == "H" else 2, "人类 vs 人类" if kind == "H" else "机器 vs 机器",
                         same, tt, same_content, tt,
                         "内容层无稳定偏好" if same_content < 10 else "**内容层存在稳定风格偏好**"))
        for pid, mp in sorted(mapping.items()):
            if mp["kind"] == kind:
                v = [r["answer"] + r["order"] for r in recs if r["pid"] == pid]
                print("    %s %s ｜ %s vs %s" % (pid, " ".join(v), mp["name_a"], mp["name_b"]))
    empt = sum(1 for r in recs if r["answer"] == "?")
    print("N4 空返回：%d/%d = %.1f%% ⇒ %s" % (empt, len(recs), 100.0 * empt / max(len(recs), 1),
                                            "通过" if 100.0 * empt / max(len(recs), 1) <= 10.0 else "**不通过**"))
    n1ok = ci[0] <= 50.0 <= ci[1]
    n2ok = agree["M"][2] < 10
    n3ok = agree["H"][2] < 10
    ok = n1ok and n2ok and n3ok
    print("总判：N1 %s ∧ N2 %s ∧ N3 %s ⇒ %s" %
          ("✅" if n1ok else "❌", "✅" if n2ok else "❌", "✅" if n3ok else "❌",
           "**解除 `A590` 限制②，能力条可对外引用**" if ok
           else "**能力条降级：含未排除的稳定偏好，须先做人类读者评价**"))
    OUT.write_text(json.dumps({"mapping": mapping, "records": recs,
                               "position": [pos, tot, ci], "agree": agree,
                               "N1": n1ok, "N2": n2ok, "N3": n3ok, "pass": ok},
                              ensure_ascii=False, indent=1), encoding="utf-8")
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
            print(" ", k, {x: v[x] for x in ("kind", "L", "d", "nl_a", "nl_b")})
        return

    def work(t):
        txt, err = call("glm", t["user"])
        ans = pick(txt)
        chosen = ""
        if ans == "A":
            chosen = mapping[t["pid"]]["name_a"]
        elif ans == "B":
            chosen = mapping[t["pid"]]["name_b"]
        return dict(pid=t["pid"], order=t["order"], answer=ans, chosen=chosen,
                    raw=(txt or "")[-160:], err=err)

    recs, done = [], 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for fu in as_completed([ex.submit(work, t) for t in tasks]):
            recs.append(fu.result())
            done += 1
            if done % 12 == 0:
                print("  %d/%d" % (done, len(tasks)), flush=True)
    recs.sort(key=lambda r: (r["pid"], r["order"]))
    report(mapping, recs)


if __name__ == "__main__":
    main()
