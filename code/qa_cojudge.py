# -*- coding: utf-8 -*-
"""`plans/751`：**承接质量判官（单臂打分）**——检验 `O3c` 是不是「承接质量」的有效代理。

用法：python -X utf8 code/qa_cojudge.py --tag a_x3base --n 10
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

RUBRIC = (
    "下面是一段中文小说片段。请**只看相邻句之间的承接**：后一句是否由前一句的内容引出"
    "（人物、动作、物件、因果、时空），而不是各自独立地罗列。\n"
    "打 1–5 分：1 = 几乎每对相邻句都各说各的；2 = 多数句对没有承接；3 = 大约一半有承接；"
    "4 = 多数句对有承接；5 = 几乎每对都紧咬。\n"
    "**只输出一个 1–5 的整数，不要解释。**\n\n"
    "---\n"
)


def judge(text: str, seed: int) -> int:
    p = RUBRIC + text + "\n"
    for i in range(4):
        try:
            out, _ = G._call(p, seed, min_len=1)
        except SystemExit:
            print("  [retry] judge #%d" % (i + 1), flush=True)
            time.sleep(65)
            continue
        m = re.search(r"[1-5]", out or "")
        if m:
            return int(m.group(0))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--seed0", type=int, default=11800)
    a = ap.parse_args()
    d = os.path.join(ROOT, "results", "pool_n19", a.tag)
    fs = sorted(f for f in os.listdir(d) if re.match(r"s.*c.*\.md$", f))[: a.n]
    t0 = time.time()

    def one(f):
        t = open(os.path.join(d, f), encoding="utf-8-sig").read().strip()
        return f, judge(t, 840000 + a.seed0 + abs(hash(f)) % 1000)

    rows = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for fut in as_completed([ex.submit(one, f) for f in fs]):
            f, s = fut.result()
            rows.append({"file": f, "score": s})
            print("  %-10s 承接 %d" % (f, s), flush=True)
    rows.sort(key=lambda r: r["file"])
    vals = [r["score"] for r in rows if r["score"]]
    out = {"tag": a.tag, "n": len(rows), "rows": rows,
           "mean": round(sum(vals) / max(len(vals), 1), 2),
           "dist": {k: sum(1 for v in vals if v == k) for k in range(1, 6)}}
    print("承接分：%s 均分 %.2f ｜分布 %s（%d calls）" % (
        a.tag, out["mean"], out["dist"], len(rows)), flush=True)
    p = os.path.join(ROOT, "results", "qa_cojudge_%s.json" % a.tag)
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ " + p + "（%.1f 分钟）" % ((time.time() - t0) / 60.0), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
