# -*- coding: utf-8 -*-
"""`plans/747`：**承接补丁的可读性判官**——配对 1–5 打分（源版 vs 补丁版，同一篇）。

用法：python -X utf8 code/qa_glue_judge.py --src-tag a_x3pgL --dst-tag a_x3pgL_w4 --n 10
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
    "下面是一段中文小说片段。请**只按语句通顺度**打分（1–5）：\n"
    "1 = 多处不成句；2 = 常有不顺的地方；3 = 能读但有明显别扭处；"
    "4 = 基本通顺；5 = 完全通顺。\n"
    "**只输出一个 1–5 的整数，不要解释。**\n\n"
    "---\n"
)


def judge(text: str, seed: int) -> int:
    p = RUBRIC + text + "\n"
    for i in range(5):
        try:
            out, _ = G._call(p, seed, min_len=1)
            break
        except SystemExit:
            print("  [retry] judge #%d" % (i + 1), flush=True)
            time.sleep(65)
            out = ""
    m = re.search(r"[1-5]", out or "")
    return int(m.group(0)) if m else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src-tag", required=True)
    ap.add_argument("--dst-tag", required=True)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed0", type=int, default=11700)
    a = ap.parse_args()
    src = os.path.join(ROOT, "results", "pool_n19", a.src_tag)
    dst = os.path.join(ROOT, "results", "pool_n19", a.dst_tag)
    fs = sorted(f for f in os.listdir(src) if re.match(r"s.*c.*\.md$", f))[: a.n]
    t0 = time.time()

    def one(f):
        t1 = open(os.path.join(src, f), encoding="utf-8-sig").read().strip()
        t2 = open(os.path.join(dst, f), encoding="utf-8-sig").read().strip()
        s1 = judge(t1, 830000 + a.seed0 + abs(hash(f)) % 1000)
        s2 = judge(t2, 830000 + a.seed0 + abs(hash(f)) % 1000 + 500)
        return f, s1, s2

    rows = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for fut in as_completed([ex.submit(one, f) for f in fs]):
            f, s1, s2 = fut.result()
            rows.append({"file": f, "src": s1, "dst": s2})
            print("  %-10s 源 %d ｜补丁 %d ｜Δ %+d" % (f, s1, s2, s2 - s1), flush=True)
    rows.sort(key=lambda r: r["file"])
    diffs = [r["dst"] - r["src"] for r in rows if r["src"] and r["dst"]]
    out = {
        "src_tag": a.src_tag, "dst_tag": a.dst_tag, "n": len(rows), "rows": rows,
        "mean_src": round(sum(r["src"] for r in rows) / max(len(rows), 1), 2),
        "mean_dst": round(sum(r["dst"] for r in rows) / max(len(rows), 1), 2),
        "mean_diff": round(sum(diffs) / max(len(diffs), 1), 2),
        "n_worse": sum(1 for d in diffs if d < 0), "n_better": sum(1 for d in diffs if d > 0),
        "n_tie": sum(1 for d in diffs if d == 0), "n_pairs": len(diffs),
    }
    print("判官：源 %.2f ｜补丁 %.2f ｜Δ %+.2f ｜变差 %d / 变好 %d / 不变 %d（%d 对，%d calls）" % (
        out["mean_src"], out["mean_dst"], out["mean_diff"], out["n_worse"], out["n_better"],
        out["n_tie"], out["n_pairs"], 2 * len(rows)), flush=True)
    p = os.path.join(ROOT, "results", "qa_glue_judge_%s.json" % a.dst_tag)
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ " + p + "（%.1f 分钟）" % ((time.time() - t0) / 60.0), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
