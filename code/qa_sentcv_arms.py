# -*- coding: utf-8 -*-
"""`plans/652`：**全部机器臂的 `sent_cv` 分布**——句长均匀性是死指纹还是可配置（0 calls）。"""
import glob
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as CO          # noqa: E402
import gen_pool_n19 as G       # noqa: E402
from cue_detect import cue_c3  # noqa: E402


def sent_cv(t):
    ss = [s for s in CO.split_sents(t) if s.strip()]
    L = [G.CJK(s) for s in ss] or [0]
    m = sum(L) / len(L)
    sd = st.pstdev(L) if len(L) > 1 else 0.0
    return sd / m if m else 0.0


def main() -> int:
    base = os.path.join(ROOT, "results", "pool_n19")
    human = []
    for f in sorted(glob.glob(os.path.join(base, "a_human_pub_3a", "s1c*.md"))):
        human.append(sent_cv(open(f, encoding="utf-8-sig").read()))
    print("人类基准 a_human_pub_3a n=%d ｜sent_cv 中位 %.3f ｜90 分位 %.3f"
          % (len(human), st.median(human), sorted(human)[int(0.9 * len(human))]))

    rows = []
    for d in sorted(os.listdir(base)):
        p = os.path.join(base, d)
        if not os.path.isdir(p) or d.startswith("a_human"):
            continue
        fs = sorted(glob.glob(os.path.join(p, "s*c*.md")))
        if len(fs) < 50:
            continue
        cvs, lens, c3z, strict = [], [], 0, 0
        for f in fs:
            t = open(f, encoding="utf-8-sig").read().strip()
            cvs.append(sent_cv(t))
            n = G.CJK(t)
            lens.append(n)
            c3 = cue_c3(t)[0]
            if c3 == 0:
                c3z += 1
        rows.append(dict(tag=d, n=len(fs), cv=st.median(cvs),
                         cv90=sorted(cvs)[int(0.9 * len(cvs))], ln=st.median(lens),
                         c3z=c3z / len(fs)))
    rows.sort(key=lambda r: -r["cv"])
    print("\n%-40s %4s %7s %7s %7s %7s" % ("臂", "n", "CV中位", "CV90", "长度", "C3=0"))
    for r in rows:
        print("%-40s %4d %7.3f %7.3f %7.0f %6.1f%%" % (r["tag"][:40], r["n"], r["cv"], r["cv90"], r["ln"], 100 * r["c3z"]))
    if rows:
        cvs = [r["cv"] for r in rows]
        print("\n臂数 %d ｜CV 中位 极差 %.3f（最高 %s %.3f，最低 %s %.3f）｜≥0.50 的臂 %d 条"
              % (len(rows), max(cvs) - min(cvs), rows[0]["tag"], max(cvs), rows[-1]["tag"], min(cvs),
                 sum(1 for c in cvs if c >= 0.50)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
