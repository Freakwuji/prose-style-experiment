# -*- coding: utf-8 -*-
"""`plans/648`：**`sent_cv` 的 0.878 是机器指纹还是语料族差异**——复刻取样恢复作者标签，0 calls。

只读：复刻 `qa_human_pub_arm.py` 的取样顺序（书目 → `windows_fixed(target=750)` → `600–900` 过滤 → `s1c%03d`），
**不写任何语料**，只恢复"第几篇属于哪位作者"，然后算人-人 / 人-机的 `sent_cv` AUC。
"""
import glob
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as CO                    # noqa: E402
import gen_pool_n19 as G                 # noqa: E402
from qa_human_strict import hz, windows_fixed   # noqa: E402

AUTHORS = ("王晋康", "何夕科幻小说合集（TXT）", "韩松")
SHORT = {"王晋康": "王晋康", "何夕科幻小说合集（TXT）": "何夕", "韩松": "韩松"}
N_TARGET = 300


def sent_cv(t: str) -> float:
    ss = [s for s in CO.split_sents(t) if s.strip()]
    lens = [G.CJK(s) for s in ss] or [0]
    m = sum(lens) / len(lens)
    sd = st.pstdev(lens) if len(lens) > 1 else 0.0
    return sd / m if m else 0.0


def books():
    fs = []
    for d in AUTHORS:
        fs += sorted(glob.glob(os.path.join(ROOT, "作品", d, "**", "*.txt"), recursive=True))
    return [f for f in fs if os.path.getsize(f) > 20_000]


def auc(pos, neg):
    if not pos or not neg:
        return 0.5
    s = 0.0
    for x in pos:
        for y in neg:
            s += 1.0 if x > y else (0.5 if x == y else 0.0)
    return s / (len(pos) * len(neg))


def main() -> int:
    raw = books()
    author_of = {}
    # 复刻：per = max(4, (n // len(fs) + 1) * 4)
    per = max(4, (N_TARGET // max(1, len(raw)) + 1) * 4)
    got = 0
    for f in raw:
        if got >= N_TARGET:
            break
        which = next(a for a in AUTHORS if os.path.join(ROOT, "作品", a) in f)
        try:
            txt = open(f, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for w in list(windows_fixed(txt, target=750))[:per]:
            if got >= N_TARGET:
                break
            if hz(w) < 600 or hz(w) > 900:
                continue
            got += 1
            author_of[got] = SHORT[which]
    print("复刻篇数 %d（应为 300）" % got)
    dist = {}
    for k in author_of.values():
        dist[k] = dist.get(k, 0) + 1
    print("作者分布", dist)
    if got != N_TARGET:
        print("未能精确复刻 ⇒ 只报分布，不报 AUC")
        return 0

    # 用磁盘上的实际文本（编号对应），按复刻标签分组
    vals = {}
    for i in range(1, N_TARGET + 1):
        p = os.path.join(ROOT, "results", "pool_n19", "a_human_pub", "s1c%03d.md" % i)
        if not os.path.exists(p):
            continue
        vals.setdefault(author_of[i], []).append(sent_cv(open(p, encoding="utf-8-sig").read()))
    mach = []
    for f in sorted(glob.glob(os.path.join(ROOT, "results", "pool_n19", "a_s2_f4", "s*c*.md"))):
        mach.append(sent_cv(open(f, encoding="utf-8-sig").read()))

    print("\n各作者 sent_cv 中位：%s" % "｜".join("%s %.3f(n=%d)" % (k, st.median(v), len(v)) for k, v in sorted(vals.items())))
    print("机器 sent_cv 中位 %.3f(n=%d)" % (st.median(mach), len(mach)))
    pairs = [("王晋康", "何夕"), ("王晋康", "韩松")]
    for a, b in pairs:
        if a in vals and b in vals:
            print("人-人 %s vs %s：AUC %.3f 分离度 %.3f" % (a, b, auc(vals[a], vals[b]), max(auc(vals[a], vals[b]), 1 - auc(vals[a], vals[b]))))
    print()
    for k, v in sorted(vals.items()):
        a = auc(mach, v)
        print("人-机 %s vs 机器：AUC %.3f 分离度 %.3f" % (k, a, max(a, 1 - a)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
