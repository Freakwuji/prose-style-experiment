# -*- coding: utf-8 -*-
"""`plans/895`：新材料的**按篇自适应扩写**（只对修剪后 <764 的篇发 1 次调用）。
用法：python -X utf8 code/qa_matvar_widen.py --tag a_mat2_p1 --n 30 --workers 2
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402
import qa_adaptive as AD          # noqa: E402
from qa_o3merge import gates      # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN = (764, 809)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--cap", type=int, default=60)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    AD.CAP[0] = a.cap
    d = os.path.join(POOL, a.tag)
    prem = open(os.path.join(d, "_premise.md"), encoding="utf-8").read().strip()

    todo = []
    for k in range(1, a.n + 1):
        f = os.path.join(d, "m%02d.md" % k)
        f2 = os.path.join(d, "m%02d_r2.md" % k)
        if not os.path.exists(f):
            continue
        t0 = AD.pipe(open(f, encoding="utf-8-sig").read().strip())
        if gates(t0)["n"] >= WIN[0]:
            continue
        if os.path.exists(f2) and os.path.getsize(f2) > 100:
            continue
        todo.append((k, t0))

    print("需扩写 %d 篇" % len(todo))

    def work(item):
        k, t0 = item
        for _ in range(4):
            try:
                out, _ = G._call(AD.WIDEN % prem + t0, 0, min_len=500)
                txt = (out or "").strip()
                if txt:
                    open(os.path.join(d, "m%02d_r2.md" % k), "w", encoding="utf-8").write(txt + "\n")
                    return k, "ok", G.CJK(txt)
            except Exception as e:                     # 429 等
                print("  ! %d 篇失败：%s" % (k, type(e).__name__))
                time.sleep(70)
        return k, "fail", 0

    ok = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(work, it) for it in todo]
        for fu in as_completed(futs):
            k, st, n = fu.result()
            ok += 1 if st == "ok" else 0
            print("  m%02d %s %d  完成 %d/%d" % (k, st, n, ok, len(todo)), flush=True)
    print("扩写成功 %d/%d ⇒ %d calls" % (ok, len(todo), ok))


if __name__ == "__main__":
    main()
