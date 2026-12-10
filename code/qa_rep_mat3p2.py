# -*- coding: utf-8 -*-
"""`plans/989l`（预注册）→ `plans/990l`（结果）：**生成侧复现性（同格重跑）**。

同一素材（`a_mat3_p2/_premise.md`，哈希必须一致）+ 同一生成器 `qa_matvar.one`，
种子换成 `k=61..120`（`seed = 910000 + k*13`，与 1..60 不重叠）⇒ 同分布独立抽样。
测 Δ_rep = μ(a_mat3_p2_rep) − μ(a_mat3_p2)，判「生成噪声是否小于 MAT_BAND 1.405」。

    python -X utf8 code/qa_rep_mat3p2.py --gen --workers 2
    python -X utf8 code/qa_rep_mat3p2.py --score
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import statistics as st
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD                              # noqa: E402
import qa_matvar as MV                                # noqa: E402
from qa_banscrub import scrub                         # noqa: E402
from qa_widen_ban937 import measure                   # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
BASE = "a_mat3_p2"
CELL = "a_mat3_p2_rep"
N = 60
K0 = 60                      # 种子偏移：k' = k + K0 ⇒ 61..120
OUT = os.path.join(ROOT, "results", "qa_rep_mat3p2.json")
MAT_BAND = 1.405
HUMAN = 3.0113
PRI = ["_r2d", "_r2c", "_lay"]
O3C = (39.13, 78.26)
WIN = (764, 900)


def sha(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def dd(tag: str) -> str:
    p = os.path.join(POOL, tag)
    os.makedirs(p, exist_ok=True)
    return p


def premise() -> str:
    p = os.path.join(dd(BASE), "_premise.md")
    if not os.path.exists(p):
        print("!! 基准格素材不存在：%s ⇒ 按预注册 §四.3 停手" % p)
        raise SystemExit(3)
    return open(p, encoding="utf-8-sig").read().strip()


def gen(workers: int) -> int:
    prem = premise()
    h = sha(prem)
    print("素材复用于 %s：sha1[:16] = %s" % (BASE, h), flush=True)
    # 素材副本落盘（内容必须与基准一致）
    copy = os.path.join(dd(CELL), "_premise.md")
    if os.path.exists(copy) and sha(open(copy, encoding="utf-8-sig").read().strip()) != h:
        print("!! 复现格素材哈希与基准不一致 ⇒ 整批作废")
        raise SystemExit(3)
    open(copy, "w", encoding="utf-8", newline="").write(prem + "\n")

    d = dd(CELL)

    def work(i):
        k = i + K0
        f = os.path.join(d, "m%02d.md" % i)
        if os.path.exists(f) and os.path.getsize(f) > 200:
            return i, 0
        for attempt in range(4):
            try:
                t = MV.one(prem, k, 1200, "")
                open(f, "w", encoding="utf-8", newline="").write(t + "\n")
                return i, 1
            except BaseException as e:                 # noqa: BLE001
                print("  m%02d 第 %d 次失败：%s" % (i, attempt + 1, type(e).__name__), flush=True)
                time.sleep(68)
        return i, -1

    calls = fails = done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(work, i) for i in range(1, N + 1)]
        for fu in as_completed(futs):
            i, c = fu.result()
            done += 1
            calls += max(c, 0)
            fails += (c < 0)
            print("  [%2d/%d] m%02d(seed k=%d) %s ｜ calls=%d"
                  % (done, N, i, i + K0, "OK" if c else ("跳过" if c == 0 else "失败"), calls), flush=True)
    n_files = sum(1 for i in range(1, N + 1)
                  if os.path.exists(os.path.join(d, "m%02d.md" % i))
                  and os.path.getsize(os.path.join(d, "m%02d.md" % i)) > 200)
    json.dump(dict(cell=CELL, base=BASE, premise_sha=h, k0=K0, calls=calls, fail=fails, files=n_files),
              open(os.path.join(d, "_gen_state.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("生成结束：%d/%d，本次 calls = %d" % (n_files, N, calls))
    return 0


def ok(p: str) -> bool:
    return os.path.exists(p) and os.path.getsize(p) > 200


def pick(tag: str, k: int) -> str | None:
    d = os.path.join(POOL, tag)
    base = os.path.join(d, "m%02d.md" % k)
    if not ok(base):
        return None
    for s in PRI:
        f = os.path.join(d, "m%02d%s.md" % (k, s))
        if ok(f):
            return f
    return base


def stats(tag: str) -> dict:
    import band_twoside as BS
    mus, cjk = [], []
    c3z = o3 = win = n764 = 0
    for k in range(1, N + 1):
        p = pick(tag, k)
        if not p:
            continue
        raw = open(p, encoding="utf-8-sig").read().strip()
        piped = AD.pipe(raw)
        n764 += (len(piped) >= 764)
        t = scrub(piped)[0]
        mus.append(measure(t)["cliche"])
        n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
        cjk.append(n)
        f = BS.feat(t)
        c3z += (f["C3"] == 0)
        o3 += (O3C[0] <= f["O3c"] <= O3C[1])
        win += (WIN[0] <= n <= WIN[1])
    m = len(mus)
    mu, sd = st.mean(mus), st.stdev(mus)
    return dict(n=m, mu=round(mu, 3), sd=round(sd, 3),
                mde=round(2.8 * sd * math.sqrt(2.0 / m), 3), ratio=round(mu / HUMAN, 3),
                pct_764=round(100.0 * n764 / m, 1), c3_zero=round(100.0 * c3z / m, 1),
                o3c_in=round(100.0 * o3 / m, 1), len_win=round(100.0 * win / m, 1),
                cjk_mean=round(st.mean(cjk), 1), cjk_min=min(cjk), cjk_max=max(cjk))


def score() -> int:
    a, b = stats(CELL), stats(BASE)
    delta = round(a["mu"] - b["mu"], 3)
    ci = round(2.8 * math.sqrt((a["sd"] ** 2 + b["sd"] ** 2) / (a["n"] + b["n"])) * math.sqrt(2.0), 3)
    res = dict(cell=CELL, base=BASE, rep=a, base_stats=b,
               delta_rep=delta, ci95=ci, ci_contains_0=abs(delta) <= ci,
               C3_ok=abs(delta) <= MAT_BAND, C4_ok=a["mde"] <= 1.5, C1_ok=a["pct_764"] >= 80.0,
               verdict=("复现通过：生成噪声 < 1.405 材料带" if abs(delta) <= MAT_BAND
                        else "生成侧不可复现：|Δ_rep| > 1.405 ⇒ MDE<1.4 的结论须降级"))
    print(json.dumps(res, ensure_ascii=False, indent=1))
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ %s" % OUT)
    return 0


def main() -> int:
    global BASE, CELL, K0, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--base", default=BASE, help="基准格（素材来源）")
    ap.add_argument("--cell", default=None, help="复现格（默认 <base>_rep）")
    ap.add_argument("--k0", type=int, default=K0)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    BASE = a.base
    CELL = a.cell or (BASE + "_rep")
    K0 = a.k0
    OUT = os.path.join(ROOT, a.out) if a.out else os.path.join(ROOT, "results", "qa_rep_%s.json" % BASE)
    return gen(a.workers) if a.gen else score()


if __name__ == "__main__":
    raise SystemExit(main())
