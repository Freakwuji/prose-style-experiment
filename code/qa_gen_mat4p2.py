# -*- coding: utf-8 -*-
"""`a_mat4_p2`（学术摘要 × 题面二）生成器：补齐 4 语域 × 3 题面网格最后缺格。

用法：
    python -X utf8 code/qa_gen_mat4p2.py --gen --workers 2
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_matvar as MV                                # noqa: E402

TAG = "a_mat4_p2"
POOL = os.path.join(ROOT, "results", "pool_n19", TAG)
N = 60


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    p = os.path.join(POOL, "_premise.md")
    body = open(p, encoding="utf-8-sig").read().strip()
    h = hashlib.sha1(body.encode("utf-8")).hexdigest()[:16]
    print("素材 %s sha1[:16]=%s" % (TAG, h))

    def work(k):
        f = os.path.join(POOL, "m%02d.md" % k)
        if os.path.exists(f) and os.path.getsize(f) > 200:
            return k, 0
        for attempt in range(4):
            try:
                t = MV.one(body, k, 1200, "")
                open(f, "w", encoding="utf-8", newline="").write(t + "\n")
                return k, 1
            except BaseException as e:                 # noqa: BLE001
                print("  m%02d 第 %d 次失败：%s" % (k, attempt + 1, type(e).__name__), flush=True)
                time.sleep(68)
        return k, -1

    calls = fails = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(work, k) for k in range(1, N + 1)]
        for i, fu in enumerate(as_completed(futs), 1):
            k, c = fu.result()
            calls += max(c, 0)
            fails += (c < 0)
            print("  [%2d/%d] %s m%02d %s ｜ calls=%d"
                  % (i, N, TAG, k, "OK" if c else ("跳过" if c == 0 else "失败"), calls), flush=True)
    n_files = sum(1 for k in range(1, N + 1)
                  if os.path.exists(os.path.join(POOL, "m%02d.md" % k))
                  and os.path.getsize(os.path.join(POOL, "m%02d.md" % k)) > 200)
    json.dump(dict(cell=TAG, premise_sha=h, calls=calls, fail=fails, files=n_files),
              open(os.path.join(POOL, "_gen_state.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("%s 生成结束：%d/%d，本次 calls = %d" % (TAG, n_files, N, calls))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
