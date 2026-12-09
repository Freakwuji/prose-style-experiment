# -*- coding: utf-8 -*-
"""诊断：`BS.feat` 到底看没看换行？（0 calls）

`qa_layout933` 里逐篇 Δ 恰好为 0，只有两种可能：
 (a) `BS.feat` 与分段无关 ⇒ 版式还原对读数**零代价**，per-cell 表是我的算式偏差；
 (b) 还原实现没真正分段 ⇒ M2 会报错，但它没报。
这里取一篇塌段稿，分别算：原文 / 手工插 5 个换行 / 去掉所有换行，比较 C3/O3c。
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD              # noqa: E402
from qa_banscrub import scrub         # noqa: E402
import band_twoside as BS             # noqa: E402
import re                             # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")

for tag in ("a_m2_p3m3", "a_mat2_p3"):
    d = os.path.join(POOL, tag)
    for k in (1, 2, 3):
        f2 = os.path.join(d, "m%02d_r2.md" % k)
        f = os.path.join(d, "m%02d.md" % k)
        src = f2 if os.path.exists(f2) and os.path.getsize(f2) > 100 else f
        raw = open(src, encoding="utf-8-sig").read().strip()
        v8 = scrub(AD.pipe(raw))[0]
        flat = re.sub(r"\s*\n\s*", "", v8)
        sents = [s for s in re.split(r"(?<=。)", flat) if s.strip()]
        cut = len(sents) // 6 or 1
        fifth = "\n".join("".join(sents[i:i + cut * 1]) for i in range(0, len(sents), cut))
        a, b, c = BS.feat(v8), BS.feat(fifth), BS.feat(flat)
        print("%s m%02d 段数 %d→插换行后 %d→全压平 %d" %
              (tag, k, v8.count("\n") + 1, fifth.count("\n") + 1, flat.count("\n") + 1))
        print("   原文   C3=%s O3c=%.2f" % (a["C3"], a["O3c"]))
        print("   插换行 C3=%s O3c=%.2f  ΔO3c=%+.2f" % (b["C3"], b["O3c"], b["O3c"] - a["O3c"]))
        print("   全压平 C3=%s O3c=%.2f  ΔO3c=%+.2f" % (c["C3"], c["O3c"], c["O3c"] - a["O3c"]))
