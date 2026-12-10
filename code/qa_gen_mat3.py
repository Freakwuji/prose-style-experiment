# -*- coding: utf-8 -*-
"""文体外推（`C` 线）：同一条情节、只换素材文体的外推格。生成 1 call/篇，评分 0 calls。

  格           素材文体      预注册        结果
  a_mat3_p1    新闻通稿      plans/970     plans/971（μ 0.911，人类 0.30×，外推成立）
  a_mat4_p1    学术摘要      plans/975     见 plans/976
  a_mat5_p1    公文通知      plans/975     见 plans/976

除素材文本的文体外，全部与九格逐项对齐：同一生成协议（`qa_matvar.one`，七拍骨架 + 约 1200 汉字）、
同一交付口径（`delivery = measure(scrub(pipe(raw)))`，0 calls）。

用法：
    python -X utf8 code/qa_gen_mat3.py --cell a_mat4_p1 --n 60 --workers 2     # 生成
    python -X utf8 code/qa_gen_mat3.py --cell a_mat4_p1 --score                # 读数（0 calls）

参照口径（`--ref`）：
    stage（默认）  与 `a_mat2_p1` **原稿阶段**比（`plans/975l` 写死：新格只有原稿 ⇒ 阶段必须对齐）
    table          与九格表 μ=1.563 比（`plans/971` 的冻结判据用的就是这个 ⇒ 复现 971 时必须用 `--ref table`）
"""
from __future__ import annotations

import argparse
import os
import statistics as st
import sys
import time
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
REF_CELL = "a_mat2_p1"                                        # 同题面相参照格
REF_TABLE_MU, REF_TABLE_SD = 1.563, 1.630                     # 九格表（混合取稿阶段）
HUMAN = 3.0113
MAT_BAND = 1.405                                              # A607 两因子分解的材料档级效应
CALLS_MAX = 200

CELLS = {
    # 第一格（plans/970 → 971）。素材文本写死，不得修改。
    "a_mat3_p1": """[cell p1m4 · 新闻通稿]
本报讯（记者 陆平）12 月 18 日 22 时 40 分许，位于城西文昌路 117 号的“知不足书店”结束当日营业。
店主周桂英（女，54 岁）将亡夫名下 213 册藏书交由上门收购的旧书商装运，成交价 3200 元。
据现场清点记录，其中 1 册《渔洋山人精华录》（民国石印本）在装箱前被单独取出，置于柜台约 4 分钟后
放回纸箱，未作保留。收购方全程未对该册书另行报价，亦未作说明。装运于 23 时 15 分结束。""",
    # 第二格（plans/975）：学术摘要语域，同一条情节。
    "a_mat4_p1": """[cell p1m5 · 学术摘要]
摘要：本文以一次藏书处置行为为个案，考察个体旧书业态中「非经济性保留动作」的表现形式与发生条件。
观察对象为某市一家个体书店歇业日的全部藏书（213 册）转让过程，店主为女性，54 岁，处置对象为其配偶遗物。
方法上采用现场清点记录与事后访谈相结合的单一案例研究，记录单位为「册」与「动作时长（分）」。
结果显示：（1）成交金额与册数之间未见稳定比例关系；（2）其中 1 册民国石印本在装箱前被单独取出，
于柜台停放约 4 分钟后重新入箱，未进入议价环节；（3）收购方对该动作未作回应，亦未单独报价。
结论认为，物品处置过程中存在与交易目的无关的短暂保留性动作，其出现与物品的情感负载相关。
研究局限：样本为单一案例，观察者仅一人，结论不宜外推至其他业态。""",
    # 第三格（plans/975）：公文通知语域，同一条情节。
    "a_mat5_p1": """[cell p1m6 · 公文通知]
关于文昌路 117 号商铺终止经营及藏书清运情况的通报
各相关科室、文昌路片区管理站：
经核实，城西文昌路 117 号“知不足书店”经营者周桂英（女，54 岁）已于 12 月 18 日 22 时 40 分终止当日营业。
现将有关情况通报如下：
一、该店现存藏书 213 册，已于当日 23 时 15 分前由收购方装运完毕，成交金额 3200 元，双方现场确认无异议。
二、清点过程中，其中 1 册《渔洋山人精华录》（民国石印本）曾单独取出置于柜台，约 4 分钟后放回原箱，
未列入成交清单。
三、收购方未就该册另行报价，亦未提出异议，现场未发生争执。
四、请片区管理站督促经营者做好场地清空与用电、消防安全隐患排查，并于 12 月 25 日前将处置结果书面报送我办。
特此通报。
（城西街道综合行政执法办公室　12 月 19 日）""",
}
ORDER = ["a_mat3_p1", "a_mat4_p1", "a_mat5_p1"]


def out_dir(cell: str) -> str:
    d = os.path.join(POOL, cell)
    os.makedirs(d, exist_ok=True)
    return d


def write_premise(cell: str) -> None:
    p = os.path.join(out_dir(cell), "_premise.md")
    if not os.path.exists(p):
        open(p, "w", encoding="utf-8").write(CELLS[cell].strip() + "\n")


def gen(cell: str, n: int, workers: int) -> int:
    write_premise(cell)
    d, prem = out_dir(cell), CELLS[cell].strip()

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
            print("  %s m%02d %s  完成 %d/%d ｜ calls=%d" % (cell, k, "生成" if c else "已有", done, n, calls), flush=True)
            if calls >= CALLS_MAX:
                print("!! 触到 call 上限 %d，停手（预算纪律）" % CALLS_MAX)
                break
    print("→ %s  n=%d ｜ 本批 calls=%d（上限 %d）" % (d, n, calls, CALLS_MAX))
    return 0


def stage_of(cell: str, n: int = 60) -> dict:
    """**0 calls** 某池格「只用原稿」（`m01..mNN.md`）的读法。

    九格表的 μ 走取稿优先级（`_r2d > _r2c > _lay > 原稿`），新格往往只有原稿 ⇒ 跨阶段相减的差里混着
    改写工序的降幅。要比就同阶段比（`plans/971` §三 的做法，`plans/975l` 直接写死为口径）。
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


def score(cell: str, n: int, ref: str = "stage") -> int:
    d = out_dir(cell)
    rows = []
    for k in range(1, n + 1):
        f = os.path.join(d, "m%02d.md" % k)
        if not os.path.exists(f):
            continue
        delivered = scrub(AD.pipe(open(f, encoding="utf-8-sig").read().strip()))[0]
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

    # 参照：stage（默认，plans/975 口径）或 table（plans/971 口径）。
    # 两支**都算**（stage_of 是 0 calls 的重算），`--ref` 只决定哪一支驱动 C3 与打印，读数文件里两支都留档。
    ref_st = stage_of(REF_CELL)
    if ref == "stage":
        r_mu, r_sd = (ref_st or {}).get("mu", REF_TABLE_MU), (ref_st or {}).get("sd", REF_TABLE_SD)
    else:
        r_mu, r_sd = REF_TABLE_MU, REF_TABLE_SD

    delta = mu - r_mu
    ci = 2.8 * ((sd ** 2 + r_sd ** 2) / n) ** 0.5
    c1 = mde <= 1.50
    c2 = mu < HUMAN
    if abs(delta) <= ci:
        c3 = "外推成立（Δ 的 95% CI 含 0）"
    elif abs(delta) <= MAT_BAND:
        c3 = "在既有材料摆幅内（|Δ| ≤ 1.405）"
    else:
        c3 = "外推失效（|Δ| > 1.405）"

    print("=" * 82)
    print("格 %s ｜ n=%d ｜ 口径 delivery=measure(scrub(pipe(raw)))，0 calls ｜ 参照 %s（%s）"
          % (cell, n, REF_CELL, "原稿阶段" if ref == "stage" else "九格表"))
    print("  μ（套话密度） = %.3f ｜ SD = %.3f ｜ MDE = %.3f ｜ ×人类 = %.2f" % (mu, sd, mde, mu / HUMAN))
    print("  clean∧ %% = %.1f ｜ 764–900 %% = %.1f（本格只有原稿阶段，**不可与九格并比**）" % (win, band))
    print("  参照：μ = %.3f ｜ SD = %.3f ｜ Δ = %+.3f ｜ 95%% CI ±%.3f" % (r_mu, r_sd, delta, ci))
    print("-" * 82)
    print("  C1 功效 MDE ≤ 1.50 ：%s（%.3f）" % ("✅" if c1 else "❌ 本格不进入任何对外句子，只报功效不足", mde))
    print("  C2 方向 μ < 3.0113 ：%s（%.3f）" % ("✅" if c2 else "❌ 只能写「未能证明」", mu))
    print("  C3 外推判据        ：%s" % c3)
    print("=" * 82)

    res = dict(cell=cell, n=n, stage="原稿", mu=round(mu, 3), sd=round(sd, 3), mde=round(mde, 3),
               ratio_human=round(mu / HUMAN, 2), win_pct=round(win, 1), band_pct=round(band, 1),
               ref=dict(cell=REF_CELL, basis=ref, mu=round(r_mu, 3), sd=round(r_sd, 3)),
               delta=round(delta, 3), ci95=round(ci, 3),
               # 两个参照都存：`--ref` 只决定哪一支驱动 C3，读数文件里两支都要留档，
               # 否则换个 --ref 重跑就把另一支的证据抹掉了（2026-12-20 踩过一次）。
               refs=dict(
                   table=dict(mu=REF_TABLE_MU, sd=REF_TABLE_SD,
                              delta=round(mu - REF_TABLE_MU, 3),
                              ci95=round(2.8 * ((sd ** 2 + REF_TABLE_SD ** 2) / n) ** 0.5, 3)),
                   stage=dict(mu=(ref_st or {}).get("mu"), sd=(ref_st or {}).get("sd"),
                              delta=(round(mu - ref_st["mu"], 3) if ref_st else None),
                              ci95=(round(2.8 * ((sd ** 2 + ref_st["sd"] ** 2) / n) ** 0.5, 3) if ref_st else None))),
               verdict=dict(C1=c1, C2=c2, C3=c3),
               per_doc=[dict(k=r["k"], cliche=round(r["cliche"], 3), cjk=r["cjk"],
                             win=r["win"], band=r["band"]) for r in rows])
    save_json(os.path.join(d, "_readings.json"), res, force=True, tag="972-mat3-score")
    print("读数已写 %s" % os.path.join(d, "_readings.json"))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell", default="a_mat3_p1", choices=ORDER)
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--ref", default="stage", choices=["stage", "table"])
    ap.add_argument("--score", action="store_true")
    a = ap.parse_args()
    return score(a.cell, a.n, a.ref) if a.score else gen(a.cell, a.n, a.workers)


if __name__ == "__main__":
    raise SystemExit(main())
