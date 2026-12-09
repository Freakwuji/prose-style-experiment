# -*- coding: utf-8 -*-
"""`plans/946`：**全池升级禁词扩写 `_r2c`** ⇒ 统一工序后重打九格表并复测功效（≤160 calls）。

工序（与 `_r2` 同一条决策规则，只换提示词）：
    每篇取 `m_kk.md`，`AD.pipe()` 后 <764 字 ⇒ 用**禁词880 提示词**扩写为 `m_kk_r2c.md`；
    否则保留原稿。短稿（交付口径 <764）做**一次**定向补扩。
复测一律走交付口径 `delivery() = measure(scrub(pipe(·))[0])`（`A584`）。

用法：
    python -X utf8 code/qa_widen_pool946.py --dry
    python -X utf8 code/qa_widen_pool946.py --workers 2
    python -X utf8 code/qa_widen_pool946.py --report      # 0 calls，只复算
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics as st
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD              # noqa: E402
import gen_pool_n19 as G              # noqa: E402
from qa_widen_ban939 import PROMPT880, RESCUE, delivery   # noqa: E402
from qa_banscrub import scrub         # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
OUT = os.path.join(ROOT, "results", "qa_widen_pool946.json")
HUM = 3.0113
CELLS = ["a_mat2_p1", "a_m2_p1m2", "a_m2_p1m3", "a_mat2_p2", "a_m2_p2m2",
         "a_m2_p2m3", "a_mat2_p3", "a_m2_p3m2", "a_m2_p3m3"]
RESCUE_CAP = 30


def need(k_file: str) -> bool:
    """该篇是否落在扩写工序范围内（pipe 后 <764）。"""
    if not (os.path.exists(k_file) and os.path.getsize(k_file) > 200):
        return False
    return len(AD.pipe(open(k_file, encoding="utf-8-sig").read().strip())) < 764


def gen(path_out: str, prompt: str) -> int:
    if os.path.exists(path_out) and os.path.getsize(path_out) > 200:
        return 0
    for _ in range(4):
        try:
            txt, _ = G._call(prompt, 946000 + abs(hash(path_out)) % 991, min_len=500)
            txt = (txt or "").strip()
            if txt and delivery(txt)["cjk"] >= 500:
                open(path_out, "w", encoding="utf-8").write(txt + "\n")
                return 1
        except Exception as e:                       # noqa: BLE001
            print("  !! %s %s" % (os.path.basename(path_out), type(e).__name__), flush=True)
            time.sleep(68)
    return -1


def gen_force(path_out: str, prompt: str, cur: dict) -> int:
    """短稿定向补扩：只在**新稿更长且 ≥764**时覆盖，否则保留原稿。"""
    for _ in range(3):
        try:
            txt, _ = G._call(prompt, 946500 + abs(hash(path_out)) % 977, min_len=500)
            txt = (txt or "").strip()
            if txt:
                m = delivery(txt)
                if m["cjk"] > cur["cjk"]:
                    open(path_out, "w", encoding="utf-8").write(txt + "\n")
                    return 1
        except Exception as e:                       # noqa: BLE001
            print("  !! rescue %s %s" % (os.path.basename(path_out), type(e).__name__), flush=True)
            time.sleep(68)
    return -1


def cell_measure(tag: str):
    """统一工序下的逐篇读数：有 _r2c 用 _r2c，否则用原稿。"""
    d = os.path.join(POOL, tag)
    vals, used = [], []
    for k in range(1, 61):
        f1 = os.path.join(d, "m%02d.md" % k)
        f2 = os.path.join(d, "m%02d_r2c.md" % k)
        if not (os.path.exists(f1) and os.path.getsize(f1) > 200):
            continue
        use2 = os.path.exists(f2) and os.path.getsize(f2) > 200
        m = delivery(open(f2 if use2 else f1, encoding="utf-8-sig").read().strip())
        vals.append(m)
        used.append((k, use2))
    if not vals:
        return None
    c = [v["cliche"] for v in vals]
    win = sum(1 for v in vals if v["win"])
    return dict(n=len(vals), mu=st.mean(c), sd=(st.stdev(c) if len(c) > 1 else 0.0),
                sw=100.0 * win / len(vals), cjk=st.mean(v["cjk"] for v in vals),
                nwide=sum(1 for _, u in used if u),
                short=sum(1 for v in vals if v["cjk"] < 764),
                long_=sum(1 for v in vals if v["cjk"] > 900))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()

    if a.report:
        render()
        return

    jobs = []
    for tag in CELLS:
        d = os.path.join(POOL, tag)
        prem = open(os.path.join(d, "_premise.md"), encoding="utf-8").read().strip()
        ks = [k for k in range(1, 61) if need(os.path.join(d, "m%02d.md" % k))]
        have = sum(1 for k in ks
                   if os.path.exists(os.path.join(d, "m%02d_r2c.md" % k))
                   and os.path.getsize(os.path.join(d, "m%02d_r2c.md" % k)) > 200)
        print("%-12s 需扩写 %2d 篇（已有 _r2c %2d）" % (tag, len(ks), have), flush=True)
        jobs += [(tag, k, prem) for k in ks]
    todo = [j for j in jobs
            if not os.path.exists(os.path.join(POOL, j[0], "m%02d_r2c.md" % j[1]))
            or os.path.getsize(os.path.join(POOL, j[0], "m%02d_r2c.md" % j[1])) <= 200]
    print("首轮待生成 %d 篇 + 补扩 ≤%d ⇒ 预算 ≤%d calls" % (len(todo), RESCUE_CAP, len(todo) + RESCUE_CAP))
    if a.dry:
        return

    calls = 0

    def one(job):
        tag, k, prem = job
        d = os.path.join(POOL, tag)
        t0 = AD.pipe(open(os.path.join(d, "m%02d.md" % k), encoding="utf-8-sig").read().strip())
        return tag, k, gen(os.path.join(d, "m%02d_r2c.md" % k), PROMPT880 % prem + "\n\n" + t0)

    if todo:
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            for idx, fu in enumerate(as_completed([ex.submit(one, j) for j in todo]), 1):
                tag, k, r = fu.result()
                calls += max(r, 0)
                if idx % 10 == 0:
                    print("  %d/%d（calls %d）" % (idx, len(todo), calls), flush=True)

    # 短稿定向补扩（每篇最多 1 次，总量 ≤ RESCUE_CAP）
    rescued = 0
    for tag in CELLS:
        d = os.path.join(POOL, tag)
        prem = open(os.path.join(d, "_premise.md"), encoding="utf-8").read().strip()
        for k in range(1, 61):
            if rescued >= RESCUE_CAP:
                break
            f2 = os.path.join(d, "m%02d_r2c.md" % k)
            if not (os.path.exists(f2) and os.path.getsize(f2) > 200):
                continue
            body = open(f2, encoding="utf-8-sig").read().strip()
            if delivery(body)["cjk"] >= 764:
                continue
            head, _, rest = (PROMPT880 % prem).partition("\n\n")
            cur = delivery(body)
            p = head + "\n\n" + (RESCUE % cur["cjk"]) + rest + "\n\n" + body
            r = gen_force(f2, p, cur)
            if r > 0:
                calls += 1
                rescued += 1
    print("补扩 %d 篇，累计 calls %d" % (rescued, calls))
    json.dump({"calls": calls, "rescued": rescued}, open(os.path.join(ROOT, "results", "qa_widen_pool946_calls.json"), "w", encoding="utf-8"), ensure_ascii=False)
    render(calls=calls, rescued=rescued)


def render(calls=None, rescued=None):
    print("\n" + "=" * 100)
    print("U1/U2：统一工序（base ∨ _r2c）下的九格表")
    print("=" * 100)
    print("%-12s %4s %8s %8s %11s %8s %8s %8s %7s %6s" %
          ("格", "n", "套话", "SD", "MDE_density", "人类×", "∧%", "汉字", "扩写篇", "越界"))
    T, cov = {}, {}
    for tag in CELLS:
        m = cell_measure(tag)
        d = os.path.join(POOL, tag)
        ks = [k for k in range(1, 61) if need(os.path.join(d, "m%02d.md" % k))]
        hv = sum(1 for k in ks if os.path.exists(os.path.join(d, "m%02d_r2c.md" % k))
                 and os.path.getsize(os.path.join(d, "m%02d_r2c.md" % k)) > 200)
        cov[tag] = (hv, len(ks))
        if m:
            T[tag] = m
            mde = 2.8 * m["sd"] * math.sqrt(2.0 / m["n"])
            m["mde"] = mde
            print("%-12s %4d %8.3f %8.3f %11.3f %8.2f %8.1f %8.1f %7d %6d" %
                  (tag, m["n"], m["mu"], m["sd"], mde, m["mu"] / HUM, m["sw"], m["cjk"],
                   m["nwide"], m["short"] + m["long_"]))
    print("\nU1 覆盖率：")
    ok1 = True
    for tag in CELLS:
        hv, n = cov[tag]
        r = 100.0 * hv / max(n, 1)
        ok1 &= (r >= 95.0 or n == 0)
        print("  %-12s %2d/%2d = %5.1f%%%s" % (tag, hv, n, r, "" if (r >= 95 or n == 0) else "  ← 不足 95%"))
    mus = [T[t]["mu"] for t in CELLS if t in T]
    sds = [T[t]["sd"] for t in CELLS if t in T]
    mds = [T[t]["mde"] for t in CELLS if t in T]
    ok3 = all(s <= 2.60 for s in sds) and all(x <= 1.50 for x in mds)
    print("\nU3 功效判据：SD 范围 %.3f–%.3f（判据 ≤2.60）｜ MDE 范围 %.3f–%.3f（判据 ≤1.50）⇒ %s"
          % (min(sds), max(sds), min(mds), max(mds), "**成立**" if ok3 else "不成立"))
    print("U5 套话 ≤2.00 的格数：%d / %d（对照旧表 5 格 ≤3.05）" % (sum(1 for x in mus if x <= 2.0), len(mus)))
    print("U2 全表范围：套话 %.3f–%.3f（%.2f–%.2f× 人类）｜ ∧ %.1f–%.1f%%"
          % (min(mus), max(mus), min(mus) / HUM, max(mus) / HUM,
             min(T[t]["sw"] for t in CELLS if t in T), max(T[t]["sw"] for t in CELLS if t in T)))
    print("总判：U1 %s 且 U3 %s ⇒ %s" % ("✅" if ok1 else "❌", "✅" if ok3 else "❌",
                                       "**统一工序后功效恢复**" if (ok1 and ok3)
                                       else "**未能证明工序混合是 SD 膨胀主因**（K2 记长期限制）"))
    json.dump({"cells": {t: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in T[t].items()}
                         for t in T},
               "coverage": cov, "U1": ok1, "U3": ok3,
               "calls": calls, "rescued": rescued, "human": HUM},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ results/qa_widen_pool946.json")


if __name__ == "__main__":
    main()
