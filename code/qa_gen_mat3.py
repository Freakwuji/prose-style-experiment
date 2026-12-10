# -*- coding: utf-8 -*-
"""文体外推第一格（`plans/970` 预注册，`C` 线首格）：新闻通稿 × 题面 p1，n=60。

**唯一变量 = 素材文本的文体**：其余全部与九格逐项对齐——
同一素材协议（`qa_matvar.one`，七拍骨架 + 约 1200 汉字）、同一交付口径
（`scrub(pipe(raw))`，0 calls）、同一评分函数（`qa_widen_ban937.measure`）。

用法：
    python -X utf8 code/qa_gen_mat3.py --n 60 --workers 4      # 生成（每篇 1 call，上限 90）
    python -X utf8 code/qa_gen_mat3.py --score                 # 读数（0 calls）
    python -X utf8 code/qa_gen_mat3.py --score --n 30          # 只看前 30 篇

判据（冻结在 `plans/970` 的 FROZEN 块里，本脚本只是执行）：
    C1  MDE ≤ 1.50
    C2  μ < 3.0113（人类基线）
    C3  Δ = μ(本格) − μ(a_mat2_p1)，95% CI = 2.8·√(SD₁²+SD₂²)/√n
        含 0 ⇒ 外推成立；不含 0 且 |Δ| ≤ 1.405 ⇒ 在既有材料摆幅内；不含 0 且 |Δ| > 1.405 ⇒ 外推失效
"""
from __future__ import annotations

import argparse
import os
import statistics as st
import time
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD                                   # noqa: E402
import qa_matvar as MV                                     # noqa: E402
from qa_banscrub import scrub                              # noqa: E402
from qa_widen_ban937 import measure                        # noqa: E402
from qa_truthguard import save_json                        # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
CELL = "a_mat3_p1"
REF_CELL, REF_MU, REF_SD = "a_mat2_p1", 1.563, 1.630          # 既有同题面格（results/qa_table954.json）
HUMAN = 3.0113
MAT_BAND = 1.405                                              # A607 两因子分解的材料档级效应
CALLS_MAX = 90

# 素材：同一条情节（旧书店·亡夫藏书），改写成**新闻通稿**语域。写死，生成前不得修改。
PREMISE = """[cell p1m4 · 新闻通稿]
本报讯（记者 陆平）12 月 18 日 22 时 40 分许，位于城西文昌路 117 号的“知不足书店”结束当日营业。
店主周桂英（女，54 岁）将亡夫名下 213 册藏书交由上门收购的旧书商装运，成交价 3200 元。
据现场清点记录，其中 1 册《渔洋山人精华录》（民国石印本）在装箱前被单独取出，置于柜台约 4 分钟后
放回纸箱，未作保留。收购方全程未对该册书另行报价，亦未作说明。装运于 23 时 15 分结束。"""


def out_dir() -> str:
    d = os.path.join(POOL, CELL)
    os.makedirs(d, exist_ok=True)
    return d


def write_premise() -> None:
    p = os.path.join(out_dir(), "_premise.md")
    if not os.path.exists(p):
        open(p, "w", encoding="utf-8").write(PREMISE.strip() + "\n")


def gen(n: int, workers: int) -> int:
    write_premise()
    d = out_dir()
    prem = PREMISE.strip()

    def work(k):
        f = os.path.join(d, "m%02d.md" % k)
        if os.path.exists(f) and os.path.getsize(f) > 200:
            return k, 0
        # 429 退避：`MV.one` 内部重试很短，撞上限会抛 SystemExit；这里包住并 68 秒退避重试。
        for attempt in range(4):
            try:
                t = MV.one(prem, k, 1200, "")
                open(f, "w", encoding="utf-8").write(t + "\n")
                return k, 1
            except BaseException as e:                     # noqa: BLE001 (含 SystemExit)
                print("  m%02d 第 %d 次失败：%s" % (k, attempt + 1, type(e).__name__), flush=True)
                time.sleep(68)
        return k, -1

    done = calls = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(work, k) for k in range(1, n + 1)]
        for fu in as_completed(futs):
            k, c = fu.result()
            done += 1
            calls += c
            print("  m%02d %s  完成 %d/%d ｜ calls=%d" % (k, "生成" if c else "已有", done, n, calls), flush=True)
            if calls >= CALLS_MAX:
                print("!! 触到 call 上限 %d，停手（预算纪律）" % CALLS_MAX)
                break
    print("→ %s  n=%d ｜ 本批 calls=%d（上限 %d）" % (d, n, calls, CALLS_MAX))
    return 0


def stage_of(cell: str, n: int = 60) -> dict:
    """**0 calls** 同阶段对照：把参照格也只用「原稿」重算一遍（`m01..mNN.md`）。

    为什么需要：九格表的 μ 走的是「取稿优先级 `_r2d > _r2c > _lay > 原稿`」⇒ 参照格里有一部分篇目用的是
    改写后的稿子，而本格**只有原稿**。直接把两者相减，差里混着「改写带来的降幅」。所以冻结判据 C3 照判
    （口径不动），同时必须报一份**同阶段**的 Δ 作为诚实对照。
    """
    d = os.path.join(POOL, cell)
    cl = []
    for k in range(1, n + 1):
        f = os.path.join(d, "m%02d.md" % k)
        if os.path.exists(f):
            cl.append(measure(scrub(AD.pipe(open(f, encoding="utf-8-sig").read().strip()))[0])["cliche"])
    if not cl:
        return {}
    sd = st.stdev(cl) if len(cl) > 1 else 0.0
    return dict(cell=cell, stage="原稿", n=len(cl), mu=round(st.mean(cl), 3), sd=round(sd, 3),
                mde=round(2.8 * sd / (len(cl) ** 0.5), 3))


def score(n: int) -> int:
    d = out_dir()
    rows = []
    for k in range(1, n + 1):
        f = os.path.join(d, "m%02d.md" % k)
        if not os.path.exists(f):
            continue
        raw = open(f, encoding="utf-8-sig").read().strip()
        delivered = scrub(AD.pipe(raw))[0]
        m = measure(delivered)
        rows.append(dict(k=k, cliche=m["cliche"], cjk=m["cjk"], win=bool(m["win"]),
                         band=764 <= m["cjk"] <= 900))
    if not rows:
        print("没有可评的稿件")
        return 1
    n = len(rows)
    cl = [r["cliche"] for r in rows]
    mu, sd = st.mean(cl), (st.stdev(cl) if n > 1 else 0.0)
    mde = 2.8 * sd / (n ** 0.5)
    win = 100.0 * st.mean([1.0 if r["win"] else 0.0 for r in rows])
    band = 100.0 * st.mean([1.0 if r["band"] else 0.0 for r in rows])

    delta = mu - REF_MU
    ci = 2.8 * ((sd ** 2 + REF_SD ** 2) / n) ** 0.5
    c1 = mde <= 1.50
    c2 = mu < HUMAN
    if abs(delta) <= ci:
        c3 = "外推成立（Δ 的 95% CI 含 0）"
    elif abs(delta) <= MAT_BAND:
        c3 = "在既有材料摆幅内（|Δ| ≤ 1.405）"
    else:
        c3 = "外推失效（|Δ| > 1.405）"

    # 同阶段对照（0 calls）：参照格也只用原稿重算，供诚实对照用，不参与 C1/C2/C3 判定。
    ref_st = stage_of(REF_CELL)
    if ref_st:
        d_stage = mu - ref_st["mu"]
        ci_stage = 2.8 * ((sd ** 2 + ref_st["sd"] ** 2) / n) ** 0.5
    else:
        d_stage = ci_stage = None

    print("=" * 78)
    print("格 %s ｜ n=%d ｜ 交付口径 scrub(pipe(raw))，与九格同口径" % (CELL, n))
    print("  μ（套话密度） = %.3f ｜ SD = %.3f ｜ MDE = %.3f ｜ ×人类 = %.2f" % (mu, sd, mde, mu / HUMAN))
    print("  clean∧ %% = %.1f ｜ 764–900 %% = %.1f" % (win, band))
    print("  对照 %s：μ = %.3f ｜ SD = %.3f ｜ Δ = %+.3f ｜ 95%% CI ±%.3f"
          % (REF_CELL, REF_MU, REF_SD, delta, ci))
    print("-" * 78)
    print("  C1 功效 MDE ≤ 1.50 ：%s（%.3f）" % ("✅" if c1 else "❌ 本格不进入任何对外句子，只报功效不足", mde))
    print("  C2 方向 μ < 3.0113 ：%s（%.3f）" % ("✅" if c2 else "❌ 只能写「未能证明」", mu))
    print("  C3 外推判据        ：%s" % c3)
    if d_stage is not None:
        print("  （诚实对照）同阶段 Δ = %+.3f（95%% CI ±%.3f）｜ 参照格 %s 只用原稿：μ = %.3f ｜ SD = %.3f"
              % (d_stage, ci_stage, REF_CELL, ref_st["mu"], ref_st["sd"]))
        print("      ↑ 冻结判据 C3 用的是表内 μ（混合阶段），这一行是**同阶段**对照；两个都报，结论按 C3 判。")
    print("=" * 78)

    res = dict(cell=CELL, n=n, mu=round(mu, 3), sd=round(sd, 3), mde=round(mde, 3),
               ratio_human=round(mu / HUMAN, 2), win_pct=round(win, 1), band_pct=round(band, 1),
               ref=dict(cell=REF_CELL, mu=REF_MU, sd=REF_SD), delta=round(delta, 3),
               ci95=round(ci, 3),
               verdict=dict(C1=c1, C2=c2, C3=c3),
               stage_matched=dict(delta=round(d_stage, 3) if d_stage is not None else None,
                                  ci95=round(ci_stage, 3) if ci_stage is not None else None,
                                  ref=ref_st or None),
               per_doc=[dict(k=r["k"], cliche=round(r["cliche"], 3), cjk=r["cjk"],
                             win=r["win"], band=r["band"]) for r in rows])
    save_json(os.path.join(d, "_readings.json"), res, force=True, tag="970-mat3-score")
    print("读数已写 %s" % os.path.join(d, "_readings.json"))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--score", action="store_true")
    a = ap.parse_args()
    return score(a.n) if a.score else gen(a.n, a.workers)


if __name__ == "__main__":
    raise SystemExit(main())
