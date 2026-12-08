# -*- coding: utf-8 -*-
"""`plans/530` 的语料准备：把**已出版作家正文**切成 700 字窗口，做成一条可做配对实验的臂。

  python -X utf8 code/qa_human_pub_arm.py --n 300 --tag a_human_pub

只用 `作品/王晋康|何夕|韩松`（已出版科幻）——**不用** `data/corpora/webnovels`（用户自己的网文，
按隐私约定只读统计、不进生成流程）。**报告只打印读数，不引用任何正文。**
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS                      # noqa: E402
from qa_human_strict import hz, windows_fixed  # noqa: E402

AUTHORS = ("王晋康", "何夕科幻小说合集（TXT）", "韩松")


def books() -> list[str]:
    fs: list[str] = []
    for d in AUTHORS:
        fs += sorted(glob.glob(os.path.join(ROOT, "作品", d, "**", "*.txt"), recursive=True))
    return [f for f in fs if os.path.getsize(f) > 20_000]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--tag", default="a_human_pub")
    ap.add_argument("--target", type=int, default=750)
    a = ap.parse_args()

    out = os.path.join(ROOT, "results", "pool_n19", a.tag)
    os.makedirs(out, exist_ok=True)
    fs = books()
    print("书目 %d 本" % len(fs))
    got = 0
    per = max(4, (a.n // max(1, len(fs)) + 1) * 4)
    for f in fs:
        if got >= a.n:
            break
        txt = open(f, encoding="utf-8", errors="ignore").read()
        for w in list(windows_fixed(txt, target=a.target))[:per]:
            if got >= a.n:
                break
            if hz(w) < 600 or hz(w) > 900:
                continue
            got += 1
            with open(os.path.join(out, "s1c%03d.md" % got), "w", encoding="utf-8") as fh:
                fh.write(w.strip() + "\n")
    print("写入 %d 篇 → %s" % (got, os.path.relpath(out, ROOT)))

    fs2 = sorted(glob.glob(os.path.join(out, "s1c*.md")))
    rows = [BS.feat(open(f, encoding="utf-8-sig").read()) for f in fs2]
    n = len(rows)
    gate = sum(1 for r in rows if 600 <= r["len"] <= 900)
    c3 = sum(1 for r in rows if r["C3"] > 0)
    inb = sum(1 for r in rows if 39.13 <= r["O3c"] <= 78.26)
    clean = sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0)
    strict = sum(1 for r in rows
                 if 600 <= r["len"] <= 900 and r["C3"] == 0 and 39.13 <= r["O3c"] <= 78.26)
    print("n=%d 长度门 %.1f%%  C3非零 %.1f%%  干净稿 %.1f%%  严格率 %.1f%%  O3c带内 %.1f%%"
          % (n, 100 * gate / n, 100 * c3 / n, 100 * clean / n, 100 * strict / n, 100 * inb / n))
    print("（对照：网文人类语料 n=399：长度门 100.0%、C3非零 23.3%、干净稿 76.7%、严格率 42.6%）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
