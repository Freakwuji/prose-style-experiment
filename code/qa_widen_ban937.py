# -*- coding: utf-8 -*-
"""`plans/937`：**带禁词清单的 widen**（同篇三方对照 base / `_r2` / `_r2b`）。

原 `qa_adaptive.WIDEN` 一字不改，只在末尾追加 `qa_v5_lexical.CLICHE` 全 24 词的禁词清单；
产物写 `m%%02d_r2b.md`，**不覆盖 `_r2`**。

用法：
    python -X utf8 code/qa_widen_ban937.py --dry
    python -X utf8 code/qa_widen_ban937.py --cells a_m2_p1m2 a_m2_p2m3 --n 30 --workers 1
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics as st
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD              # noqa: E402
import band_twoside as BS             # noqa: E402
import qa_v5_lexical as LEX           # noqa: E402
import gen_pool_n19 as G              # noqa: E402
from qa_banscrub import scrub         # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
WIN = (764, 809)

WIDEN_BAN = AD.WIDEN + (
    "\n【硬约束】扩写时**不得使用下列词**（一个都不能出现）：%s。"
    "若原稿已出现这些词，请在扩写时一并改写掉。"
) % ("、".join(LEX.CLICHE))


def measure(t):
    n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
    f = BS.feat(t)
    return dict(cliche=LEX.feats(t)["cliche"], cjk=n,
                win=WIN[0] <= n <= WIN[1] and f["C3"] == 0 and 39.13 <= f["O3c"] <= 78.26)


def paired(a, b):
    d = [y - x for x, y in zip(a, b)]
    n = len(d)
    sd = st.stdev(d) if n > 1 else 0.0
    return dict(n=n, mean=round(st.mean(d), 4) if n else 0.0, sd=round(sd, 4),
                mde=round(2.8 * sd / (n ** 0.5), 4) if n else 0.0,
                down=sum(1 for x in d if x < 0), up=sum(1 for x in d if x > 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", nargs="*", default=["a_m2_p1m2", "a_m2_p2m3"])
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--dry", action="store_true", help="只列选稿与提示词，不发调用")
    a = ap.parse_args()

    jobs = []
    for tag in a.cells:
        d = os.path.join(POOL, tag)
        prem = open(os.path.join(d, "_premise.md"), encoding="utf-8").read().strip()
        picked = []
        for k in range(1, 61):
            f1, f2 = os.path.join(d, "m%02d.md" % k), os.path.join(d, "m%02d_r2.md" % k)
            if os.path.exists(f1) and os.path.exists(f2) and os.path.getsize(f2) > 100:
                picked.append(k)
            if len(picked) >= a.n:
                break
        print("%s：可选 %d 篇（base 与 _r2 同时存在），取 %d 篇" % (tag, len(picked), min(len(picked), a.n)))
        for k in picked[:a.n]:
            jobs.append((tag, k, prem))
    print("总任务 %d 篇 ⇒ ≤%d calls" % (len(jobs), len(jobs)))
    if a.dry:
        print("\n提示词头部预览：\n" + WIDEN_BAN[:260].replace("\n", " ⏎ ") + " …")
        return

    def work(job):
        tag, k, prem = job
        d = os.path.join(POOL, tag)
        out = os.path.join(d, "m%02d_r2b.md" % k)
        if os.path.exists(out) and os.path.getsize(out) > 200:
            return tag, k, "skip"
        t0 = AD.pipe(open(os.path.join(d, "m%02d.md" % k), encoding="utf-8-sig").read().strip())
        for _ in range(4):
            try:
                txt, _ = G._call(WIDEN_BAN % prem + "\n\n" + t0, 917000 + k * 11, min_len=500)
                txt = (txt or "").strip()
                if len(re.sub(r"[^\u4e00-\u9fff]", "", txt)) >= 500:
                    open(out, "w", encoding="utf-8").write(txt + "\n")
                    return tag, k, len(txt)
            except Exception as e:                       # noqa: BLE001
                print("  !! %s m%02d %s" % (tag, k, type(e).__name__), flush=True)
                import time
                time.sleep(68)
        return tag, k, "fail"

    done = calls = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(work, j) for j in jobs]
        for fu in as_completed(futs):
            tag, k, info = fu.result()
            done += 1
            if info not in ("skip", "fail"):
                calls += 1
            if done % 5 == 0 or info == "fail":
                print("  %s m%02d %s ⇒ %d/%d（新调用 %d）" % (tag, k, info, done, len(jobs), calls), flush=True)

    print("\n" + "=" * 88)
    print("同篇三方对照（base / `_r2` 无禁词 / `_r2b` 带禁词；均过 pipe+scrub 后测）")
    print("=" * 88)
    cb, c2, c2b, wb, w2, w2b, nb = [], [], [], [], [], [], 0
    band = 0
    for tag in a.cells:
        d = os.path.join(POOL, tag)
        for k in range(1, 61):
            f1 = os.path.join(d, "m%02d.md" % k)
            f2 = os.path.join(d, "m%02d_r2.md" % k)
            f3 = os.path.join(d, "m%02d_r2b.md" % k)
            if not (os.path.exists(f1) and os.path.exists(f2) and os.path.exists(f3)):
                continue
            m1 = measure(scrub(AD.pipe(open(f1, encoding="utf-8-sig").read().strip()))[0])
            m2 = measure(scrub(AD.pipe(open(f2, encoding="utf-8-sig").read().strip()))[0])
            m3 = measure(scrub(AD.pipe(open(f3, encoding="utf-8-sig").read().strip()))[0])
            cb.append(m1["cliche"])
            c2.append(m2["cliche"])
            c2b.append(m3["cliche"])
            wb.append(m1["win"])
            w2.append(m2["win"])
            w2b.append(m3["win"])
            nb += 1
            band += 600 <= m3["cjk"] <= 900
    if not nb:
        print("（无三方齐备稿件）")
        raise SystemExit

    d_ban = paired(c2, c2b)
    d_res = paired(cb, c2b)
    print("n = %d 篇" % nb)
    print("套话均值：base %.3f ｜ _r2 %.3f ｜ **_r2b %.3f**（%.2f 倍 _r2）" %
          (st.mean(cb), st.mean(c2), st.mean(c2b), st.mean(c2b) / max(st.mean(c2), 1e-9)))
    print("N1 禁词效应 Δ(_r2b−_r2) = **%+.3f**（SD %.3f，配对 MDE %.3f）⇒ %s；降 %d 篇 / 升 %d 篇" %
          (d_ban["mean"], d_ban["sd"], d_ban["mde"],
           "**显著降**" if d_ban["mean"] <= -d_ban["mde"] else ("显著升" if d_ban["mean"] >= d_ban["mde"] else "**在 MDE 内：未能证明有效**"),
           d_ban["down"], d_ban["up"]))
    print("N4 残余代价 Δ(_r2b−base) = %+.3f（配对 MDE %.3f）" % (d_res["mean"], d_res["mde"]))
    print("N2 落窗率：base %.1f%% ｜ _r2 %.1f%% ｜ _r2b %.1f%% ⇒ N2 %s" %
          (100.0 * st.mean(wb), 100.0 * st.mean(w2), 100.0 * st.mean(w2b),
           "成立" if st.mean(w2b) >= st.mean(w2) - 0.05 else "**不成立**"))
    print("N3 `_r2b` 汉字数落在 600–900 的比例：%.1f%% ⇒ N3 %s" %
          (100.0 * band / nb, "成立" if band / nb >= 0.70 else "**不成立**"))
    ok = (d_ban["mean"] <= -d_ban["mde"]) and (st.mean(w2b) >= st.mean(w2) - 0.05)
    print("\n总判：**%s**" % ("widen 的套话代价**可用提示词消除**" if ok else "**未能证明可消除**"))
    out = dict(n=nb, base=round(st.mean(cb), 4), r2=round(st.mean(c2), 4), r2b=round(st.mean(c2b), 4),
               d_ban=d_ban, residual=d_res,
               win_base=round(100 * st.mean(wb), 1), win_r2=round(100 * st.mean(w2), 1),
               win_r2b=round(100 * st.mean(w2b), 1), band_pct=round(100.0 * band / nb, 1),
               verdict="removable" if ok else "not_proven", calls=calls)
    p = os.path.join(ROOT, "results", "qa_widen_ban937.json")
    open(p, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    print("→", p)


if __name__ == "__main__":
    main()
