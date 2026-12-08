# -*- coding: utf-8 -*-
"""`plans/650`：**修好何夕的编码，建三作者人类臂** `a_human_pub_3a`（王/何夕/韩 各 100），0 calls。

解码顺序 `utf-8` → `gb18030` → `utf-8(errors=ignore)`；取样同 `plans/530`（`windows_fixed(target=750)`、`600–900`、按作者配额）。
另算：严格率（术前/手术后）、`sent_cv` 人-人 三对 / 人-机 三人。只报读数，不引用正文。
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
from qa_mech_full import combo                   # noqa: E402

AUTHORS = ("王晋康", "何夕科幻小说合集（TXT）", "韩松")
SHORT = {"王晋康": "王晋康", "何夕科幻小说合集（TXT）": "何夕", "韩松": "韩松"}
QUOTA = 100


def read_any(path: str) -> str:
    raw = open(path, "rb").read()
    for enc in ("utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def sent_cv(t: str) -> float:
    ss = [s for s in CO.split_sents(t) if s.strip()]
    L = [G.CJK(s) for s in ss] or [0]
    m = sum(L) / len(L)
    sd = st.pstdev(L) if len(L) > 1 else 0.0
    return sd / m if m else 0.0


def auc(pos, neg):
    if not pos or not neg:
        return 0.5
    s = 0.0
    for x in pos:
        for y in neg:
            s += 1.0 if x > y else (0.5 if x == y else 0.0)
    return s / (len(pos) * len(neg))


def main() -> int:
    out = os.path.join(ROOT, "results", "pool_n19", "a_human_pub_3a")
    os.makedirs(out, exist_ok=True)
    for old in glob.glob(os.path.join(out, "s1c*.md")):
        os.remove(old)
    tag = 0
    vals = {}
    for a in AUTHORS:
        fs = [f for f in sorted(glob.glob(os.path.join(ROOT, "作品", a, "**", "*.txt"), recursive=True))
              if os.path.getsize(f) > 20_000]
        got = 0
        for f in fs:
            if got >= QUOTA:
                break
            txt = read_any(f)
            for w in windows_fixed(txt, target=750):
                if got >= QUOTA:
                    break
                if hz(w) < 600 or hz(w) > 900:
                    continue
                got += 1
                tag += 1
                with open(os.path.join(out, "s1c%03d.md" % tag), "w", encoding="utf-8") as fh:
                    fh.write(w.strip() + "\n")
                vals.setdefault(SHORT[a], []).append((w.strip(), sent_cv(w)))
        print("%-4s 书目 %2d 本 ⇒ 窗口 %3d" % (SHORT[a], len(fs), got))
    print("合计 %d 篇" % tag)

    texts = [t for k in vals for t, _ in vals[k]]
    n = len(texts)
    gate = sum(1 for t in texts if 600 <= G.CJK(t) <= 900)
    c3z = sum(1 for t in texts if cue_c3(t)[0] == 0)
    ob = sum(1 for t in texts if 39.13 <= BS.feat(t)["O3c"] <= 78.26)
    strict = sum(1 for t in texts if 600 <= G.CJK(t) <= 900 and cue_c3(t)[0] == 0 and 39.13 <= BS.feat(t)["O3c"] <= 78.26)
    after = sum(1 for t in texts if (lambda o: 600 <= G.CJK(o) <= 900 and cue_c3(o)[0] == 0 and 39.13 <= BS.feat(o)["O3c"] <= 78.26)(combo(t)[0]))
    print("n=%d 长度门 %.1f%%  C3=0 %.1f%%  O3c带内 %.1f%%  严格率 %.1f%% → 手术后 %.1f%% ｜ sent_cv 中位 %.3f"
          % (n, 100 * gate / n, 100 * c3z / n, 100 * ob / n, 100 * strict / n, 100 * after / n,
             st.median(sent_cv(t) for t in texts)))

    print("\n各作者 sent_cv 中位：%s" % "｜".join("%s %.3f(n=%d)" % (k, st.median(v for _, v in vals[k]), len(vals[k])) for k in vals))
    ks = [k for k in ("王晋康", "何夕", "韩松") if k in vals]
    for i in range(len(ks)):
        for j in range(i + 1, len(ks)):
            A, B = [v for _, v in vals[ks[i]]], [v for _, v in vals[ks[j]]]
            a = auc(A, B)
            print("人-人 %s vs %s：分离度 %.3f" % (ks[i], ks[j], max(a, 1 - a)))
    mach = [sent_cv(open(f, encoding="utf-8-sig").read())
            for f in sorted(glob.glob(os.path.join(ROOT, "results", "pool_n19", "a_s2_f4", "s*c*.md")))]
    print()
    for k in ks:
        a = auc(mach, [v for _, v in vals[k]])
        print("人-机 %s vs 机器：分离度 %.3f" % (k, max(a, 1 - a)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
