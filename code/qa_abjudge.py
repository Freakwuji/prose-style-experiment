# -*- coding: utf-8 -*-
"""`plans/753`：**强制 A/B 对比判官**——同骨架两臂二选一，回答「`O3c` 高的那篇承接是否真的更紧」。

用法：python -X utf8 code/qa_abjudge.py --tag-a a_x3base --tag-b a_x3pg --n 10
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402

HEAD = (
    "下面有两段**同一情节**的中文小说片段（甲、乙）。请判断：**哪一段的相邻句之间承接更紧**"
    "（后一句更多由前一句的人物/动作/物件/因果引出，而不是各说各的）。\n"
    "只能回答三种之一：**甲**、**乙**、**差不多**。**只输出这两个字或三个字，不要解释。**\n\n"
)


def ask(t1: str, t2: str, seed: int) -> str:
    p = HEAD + "=== 甲 ===\n" + t1 + "\n\n=== 乙 ===\n" + t2 + "\n"
    for i in range(4):
        try:
            out, _ = G._call(p, seed, min_len=1)
        except SystemExit:
            print("  [retry] #%d" % (i + 1), flush=True)
            time.sleep(65)
            continue
        out = (out or "").strip()
        if "差不多" in out or "平" in out:
            return "tie"
        if "甲" in out:
            return "A"
        if "乙" in out:
            return "B"
        return "?"
    return "?"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag-a", required=True)
    ap.add_argument("--tag-b", required=True)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--seed0", type=int, default=11900)
    a = ap.parse_args()
    da = os.path.join(ROOT, "results", "pool_n19", a.tag_a)
    db = os.path.join(ROOT, "results", "pool_n19", a.tag_b)
    fs = sorted(f for f in os.listdir(da) if re.match(r"s.*c.*\.md$", f))
    fs = [f for f in fs if os.path.exists(os.path.join(db, f))][: a.n]

    def one(idx_f):
        idx, f = idx_f
        ta = open(os.path.join(da, f), encoding="utf-8-sig").read().strip()
        tb = open(os.path.join(db, f), encoding="utf-8-sig").read().strip()
        # 位置交替：偶数篇 A 在前，奇数篇 B 在前 ⇒ 位置偏差可测
        a_first = idx % 2 == 0
        first, second = (ta, tb) if a_first else (tb, ta)
        pick = ask(first, second, 850000 + a.seed0 + idx)
        if pick == "A":
            winner = a.tag_a if a_first else a.tag_b
        elif pick == "B":
            winner = a.tag_b if a_first else a.tag_a
        else:
            winner = pick
        return f, a_first, pick, winner

    rows = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for fut in as_completed([ex.submit(one, (i, f)) for i, f in enumerate(fs)]):
            f, a_first, pick, winner = fut.result()
            rows.append({"file": f, "a_first": a_first, "pick": pick, "winner": winner})
            print("  %-10s A在前=%s ｜选 %-4s ⇒ %s" % (f, a_first, pick, winner), flush=True)
    rows.sort(key=lambda r: r["file"])
    n = len(rows)
    win_a = sum(1 for r in rows if r["winner"] == a.tag_a)
    win_b = sum(1 for r in rows if r["winner"] == a.tag_b)
    ties = sum(1 for r in rows if r["winner"] == "tie")
    bad = sum(1 for r in rows if r["winner"] == "?")
    pos_first = sum(1 for r in rows if (r["pick"] == "A" and r["a_first"]) or
                    (r["pick"] == "B" and not r["a_first"]))
    out = {"tag_a": a.tag_a, "tag_b": a.tag_b, "n": n, "rows": rows,
           "win_a": win_a, "win_b": win_b, "ties": ties, "unparsed": bad,
           "pos_first_rate": round(pos_first / max(n, 1), 3)}
    print("%s 胜 %d ｜%s 胜 %d ｜平 %d ｜无法解析 %d ｜选「甲位」比例 %.2f（%d calls）" % (
        a.tag_a, win_a, a.tag_b, win_b, ties, bad, out["pos_first_rate"], n), flush=True)
    p = os.path.join(ROOT, "results", "qa_ab_%s_vs_%s.json" % (a.tag_a, a.tag_b))
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ " + p, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
