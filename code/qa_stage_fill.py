# -*- coding: utf-8 -*-
"""`plans/977l`：给**文体外推三格**补齐第 8 步工序（守词扩写 `_r2c` + 版式还原 `_lay`），使其与九格**同工序可比**。

背景：九格的 μ/SD/MDE/clean∧/764–900 全部走取稿优先级 `_r2d > _r2c > _lay > 原稿`（`qa_table954.py`），
而三格此前只有原稿 ⇒ 那两个率列（clean∧、764–900）与九格**根本不可比**（`plans/971` §五、`plans/976` §五 已声明）。
本脚本用**逐字相同**的工序补上：扩写提示词、短稿补扩规则、版式还原拆分规则全部 import 自既有实现，不另写一套。

  · 扩写：`qa_widen_pool946.need / gen / gen_force` + `qa_widen_ban939.PROMPT880 / RESCUE`（1 call/篇）
  · 版式还原：`qa_layout933.paras / split_balanced / gates`（0 calls）

用法：
    python -X utf8 code/qa_stage_fill.py --dry                     # 0 calls：只报每格需扩写几篇
# 纪律：非默认 --cells 且不给 --out 时，输出名自动变成 qa_stage_fill_<tag>.json，
#       绝不覆盖 977（A622 真值）。新增批次一律显式 --out 更清楚。
    python -X utf8 code/qa_stage_fill.py --workers 2               # 跑扩写（三格，硬上限 200 calls）
    python -X utf8 code/qa_stage_fill.py --lay                     # 0 calls：写 _lay（格内 + 格子目录各一份）
    python -X utf8 code/qa_stage_fill.py --report                  # 0 calls：同工序读数 + 与九格并比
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

import qa_adaptive as AD                                      # noqa: E402
from qa_banscrub import scrub                                 # noqa: E402
from qa_widen_ban939 import PROMPT880, RESCUE, delivery        # noqa: E402
from qa_widen_pool946 import need, gen, gen_force              # noqa: E402  ← 与九格逐字相同的工序
from qa_layout933 import paras, split_balanced, gates          # noqa: E402
from qa_truthguard import save_json                            # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
CELLS = ["a_mat3_p1", "a_mat4_p1", "a_mat5_p1"]
REF = "a_mat2_p1"
HUM = 3.0113
MAT_BAND = 1.405
PRI = ["_r2d", "_r2c", "_lay"]
CALLS_MAX = 200
RESCUE_CAP = 30
OUT_DEFAULT = os.path.join(ROOT, "results", "qa_stage_fill977.json")
OUT = OUT_DEFAULT          # 可在 main 里被 --out 覆盖（新批次必须显式改，见 plans/985l）
CALLS_OUT_DEFAULT = os.path.join(ROOT, "results", "qa_stage_fill977_calls.json")
CALLS_OUT = CALLS_OUT_DEFAULT


def rd(p: str) -> str:
    return open(p, encoding="utf-8-sig").read().strip()


def ok(p: str) -> bool:
    return os.path.exists(p) and os.path.getsize(p) > 200


def premise(tag: str) -> str:
    return open(os.path.join(POOL, tag, "_premise.md"), encoding="utf-8").read().strip()


def pick(tag: str, k: int) -> str | None:
    d = os.path.join(POOL, tag)
    base = os.path.join(d, "m%02d.md" % k)
    if not ok(base):
        return None
    for suf in PRI:
        f = os.path.join(d, "m%02d%s.md" % (k, suf))
        if ok(f):
            return f
    return base


def cell_row(tag: str) -> dict:
    """同工序读数（完全复刻 `qa_table954.py` 的取稿与口径）。"""
    ms = []
    for k in range(1, 61):
        p = pick(tag, k)
        if p:
            ms.append(delivery(rd(p)))
    if not ms:
        return {}
    c = [m["cliche"] for m in ms]
    sd = st.stdev(c) if len(c) > 1 else 0.0
    return dict(n=len(c), mu=round(st.mean(c), 3), sd=round(sd, 3),
                mde=round(2.8 * sd * math.sqrt(2.0 / len(c)), 3),
                ratio_human=round(st.mean(c) / HUM, 2),
                win=round(100.0 * sum(1 for m in ms if m["win"]) / len(ms), 1),
                band=round(100.0 * sum(1 for m in ms if 764 <= m["cjk"] <= 900) / len(ms), 1),
                cjk=round(st.mean(m["cjk"] for m in ms), 1))


def do_lay(tags) -> None:
    """版式还原：与 `qa_layout933.py --write` 同一规则（源 = `_r2c` 优先，否则原稿；按原稿段数拆回）。"""
    for tag in tags:
        d = os.path.join(POOL, tag)
        od = os.path.join(d + "_lay")
        os.makedirs(od, exist_ok=True)
        n_written = 0
        for k in range(1, 61):
            base = os.path.join(d, "m%02d.md" % k)
            if not ok(base):
                continue
            f2 = os.path.join(d, "m%02d_r2c.md" % k)
            src = f2 if ok(f2) else base
            v8 = scrub(AD.pipe(rd(src)))[0]
            if len(paras(v8)) != 1:                     # 只有被管道压成一段的才需要还原
                continue
            n_target = len(paras(rd(base)))
            rst = split_balanced(v8, max(2, n_target))
            if len(rst) < 2:
                continue
            t2 = "\n".join(rst)
            assert gates(t2)["cjk"] == gates(v8)["cjk"], "版式还原不许增删汉字"
            open(os.path.join(od, "m%02d.md" % k), "w", encoding="utf-8").write(t2 + "\n")
            open(os.path.join(d, "m%02d_lay.md" % k), "w", encoding="utf-8").write(t2 + "\n")
            n_written += 1
        print("%-12s 版式还原写出 %d 篇（格内 _lay.md + %s_lay/）" % (tag, n_written, tag), flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--lay", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--cells", nargs="*", default=CELLS)
    ap.add_argument("--out", default=None, help="读数输出路径（新批次必须给，防覆盖旧真值）")
    ap.add_argument("--calls-out", dest="calls_out", default=None)
    a = ap.parse_args()
    global OUT, CALLS_OUT
    tags = a.cells
    if a.out:
        OUT = a.out if os.path.isabs(a.out) else os.path.join(ROOT, a.out)
    elif tags != CELLS:
        # 非默认批次：绝不写 977 那份（A622 的真值），按 tag 自动命名
        OUT = os.path.join(ROOT, "results", "qa_stage_fill_%s.json" % "_".join(tags))
    if a.calls_out:
        CALLS_OUT = a.calls_out if os.path.isabs(a.calls_out) else os.path.join(ROOT, a.calls_out)
    else:
        CALLS_OUT = OUT.replace(".json", "_calls.json")

    if a.lay:
        do_lay(tags)
        return 0
    if a.report:
        return report(tags)

    jobs = []
    for tag in tags:
        d = os.path.join(POOL, tag)
        prem = premise(tag)
        ks = [k for k in range(1, 61) if need(os.path.join(d, "m%02d.md" % k))]
        have = sum(1 for k in ks if ok(os.path.join(d, "m%02d_r2c.md" % k)))
        print("%-12s 需扩写 %2d 篇（已有 _r2c %2d）" % (tag, len(ks), have), flush=True)
        jobs += [(tag, k, prem) for k in ks]
    todo = [(t, k, p) for (t, k, p) in jobs if not ok(os.path.join(POOL, t, "m%02d_r2c.md" % k))]
    print("待扩写 %d 篇 + 补扩 ≤%d ⇒ 预算 ≤%d calls（硬上限 %d）"
          % (len(todo), RESCUE_CAP, len(todo) + RESCUE_CAP, CALLS_MAX), flush=True)
    if a.dry:
        return 0

    calls = 0

    def one(job):
        tag, k, prem = job
        d = os.path.join(POOL, tag)
        t0 = AD.pipe(rd(os.path.join(d, "m%02d.md" % k)))
        prompt = PROMPT880 % prem + "\n\n" + t0
        for attempt in range(4):
            try:
                return tag, k, gen(os.path.join(d, "m%02d_r2c.md" % k), prompt)
            except BaseException as e:                        # noqa: BLE001（含 SystemExit：429 风暴）
                print("  %s m%02d 第 %d 次失败：%s" % (tag, k, attempt + 1, type(e).__name__), flush=True)
                time.sleep(68)
        return tag, k, -1

    if todo:
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            for idx, fu in enumerate(as_completed([ex.submit(one, j) for j in todo]), 1):
                tag, k, r = fu.result()
                calls += max(r, 0)
                if idx % 10 == 0:
                    print("  %d/%d（calls %d）" % (idx, len(todo), calls), flush=True)
                if calls >= CALLS_MAX:
                    print("!! 触到上限 %d，停手" % CALLS_MAX, flush=True)
                    break

    # 短稿定向补扩（每篇最多 1 次，与 946 同规则）
    rescued = 0
    for tag in tags:
        d = os.path.join(POOL, tag)
        prem = premise(tag)
        for k in range(1, 61):
            if rescued >= RESCUE_CAP:
                break
            f2 = os.path.join(d, "m%02d_r2c.md" % k)
            if not ok(f2):
                continue
            body = rd(f2)
            cur = delivery(body)
            if cur["cjk"] >= 764:
                continue
            head, _, rest = (PROMPT880 % prem).partition("\n\n")
            p = head + "\n\n" + (RESCUE % cur["cjk"]) + rest + "\n\n" + body
            r = gen_force(f2, p, cur)
            if r > 0:
                calls += 1
                rescued += 1
    print("补扩 %d 篇，累计 calls %d" % (rescued, calls), flush=True)
    json.dump(dict(calls=calls, rescued=rescued), open(os.path.join(ROOT, "results", "qa_stage_fill977_calls.json"),
                                                      "w", encoding="utf-8"), ensure_ascii=False)
    return report(tags)


def report(tags) -> int:
    print("=" * 96)
    print("工序补齐后的同工序读数（取稿优先级 %s > 原稿，口径 delivery）" % " > ".join(PRI))
    ref = cell_row(REF)
    print("%-12s %4s %8s %8s %8s %8s %7s %8s %7s" %
          ("格", "n", "μ", "×人类", "SD", "MDE", "clean∧%", "764-900%", "汉字"))
    res = dict(ref=dict(cell=REF, **ref), cells={})
    for tag in [REF] + list(tags):
        r = cell_row(tag)
        if not r:
            continue
        if tag != REF:
            r["delta"] = round(r["mu"] - ref["mu"], 3)
            r["ci95"] = round(2.8 * math.sqrt((r["sd"] ** 2 + ref["sd"] ** 2) / (r["n"] + ref["n"])) * math.sqrt(2), 3)
            r["P3_in_band"] = abs(r["delta"]) <= MAT_BAND
        res["cells"][tag] = r
        print("%-12s %4d %8.3f %8.2f %8.3f %8.3f %7.1f %8.1f %7.1f" %
              (tag, r["n"], r["mu"], r["ratio_human"], r["sd"], r["mde"], r["win"], r["band"], r["cjk"]))
    print("-" * 96)
    print("判据：P1 覆盖率（每格 _r2c 覆盖全部需扩写篇 + _lay 已写）｜P2 两列可与九格并比（同工序）｜P3 |Δ| ≤ 1.405")
    for tag in tags:
        r = res["cells"].get(tag)
        if r:
            print("  %-12s Δ=%+.3f ｜ 95%%CI ±%.3f ｜ P3 %s" %
                  (tag, r.get("delta", 0), r.get("ci95", 0), "✅ 带内" if r.get("P3_in_band") else "❌ 出带"))
    print("=" * 96)
    save_json(OUT, res, force=True, tag="977-stage-fill")
    print("读数已写 %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
