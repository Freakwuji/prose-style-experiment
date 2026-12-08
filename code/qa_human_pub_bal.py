# -*- coding: utf-8 -*-
"""`plans/649` 的修正臂：**按作者配平**的人类窗口（王晋康 / 何夕 / 韩松 各 100 篇）。

原臂 `a_human_pub` 因书目顺序 + 每本上限，实际是 **王晋康 288 / 韩松 12 / 何夕 0**（见 `plans/649` `A221`）。
本脚本同样只读已出版作家 txt，切 700–800 字窗口，写入新臂 `a_human_pub_bal`，并打印读数。

  python -X utf8 code/qa_human_pub_bal.py
"""
import glob
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS                       # noqa: E402
import cohesion as CO                           # noqa: E402
import gen_pool_n19 as G                        # noqa: E402
from cue_detect import cue_c3                   # noqa: E402
from qa_human_strict import hz, windows_fixed    # noqa: E402

AUTHORS = ("王晋康", "何夕科幻小说合集（TXT）", "韩松")
SHORT = {"王晋康": "王晋康", "何夕科幻小说合集（TXT）": "何夕", "韩松": "韩松"}
PER_AUTHOR = 100


def sent_cv(t):
    ss = [s for s in CO.split_sents(t) if s.strip()]
    lens = [G.CJK(s) for s in ss] or [0]
    m = sum(lens) / len(lens)
    sd = st.pstdev(lens) if len(lens) > 1 else 0.0
    return sd / m if m else 0.0


def main() -> int:
    out = os.path.join(ROOT, "results", "pool_n19", "a_human_pub_bal")
    os.makedirs(out, exist_ok=True)
    tag = 0
    report = {}
    for a in AUTHORS:
        fs = [f for f in sorted(glob.glob(os.path.join(ROOT, "作品", a, "**", "*.txt"), recursive=True))
              if os.path.getsize(f) > 20_000]
        got = 0
        for f in fs:
            if got >= PER_AUTHOR:
                break
            txt = open(f, encoding="utf-8", errors="ignore").read()
            for w in windows_fixed(txt, target=750):
                if got >= PER_AUTHOR:
                    break
                if hz(w) < 600 or hz(w) > 900:
                    continue
                got += 1
                tag += 1
                with open(os.path.join(out, "s1c%03d.md" % tag), "w", encoding="utf-8") as fh:
                    fh.write(w.strip() + "\n")
        report[SHORT[a]] = got
        print("%-4s 书目 %2d 本 ⇒ 窗口 %3d" % (SHORT[a], len(fs), got))
    print("合计 %d 篇（目标 %d）" % (tag, PER_AUTHOR * len(AUTHORS)))

    rows = []
    for f in sorted(glob.glob(os.path.join(out, "s1c*.md"))):
        t = open(f, encoding="utf-8-sig").read()
        v = BS.feat(t)
        rows.append(dict(len=G.CJK(t), c3=cue_c3(t)[0], o3c=v["O3c"], cv=sent_cv(t)))
    n = len(rows)
    gate = sum(1 for r in rows if 600 <= r["len"] <= 900)
    c3z = sum(1 for r in rows if r["c3"] == 0)
    ob = sum(1 for r in rows if 39.13 <= r["o3c"] <= 78.26)
    strict = sum(1 for r in rows if 600 <= r["len"] <= 900 and r["c3"] == 0 and 39.13 <= r["o3c"] <= 78.26)
    print("n=%d 长度门 %.1f%%  C3=0 %.1f%%  O3c带内 %.1f%%  严格率 %.1f%%  sent_cv 中位 %.3f"
          % (n, 100 * gate / n, 100 * c3z / n, 100 * ob / n, 100 * strict / n, st.median(r["cv"] for r in rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
