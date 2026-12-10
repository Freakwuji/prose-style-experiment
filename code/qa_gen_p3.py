# -*- coding: utf-8 -*-
"""`plans/992l`（预注册）→ `plans/994l`（结果）：**第三题面（医院走廊）× 新闻/公文/学术**。

目的：把 `A626` 的「序不变」（两题面下 小说 > 新闻 > 公文）升到**三题面**。
题面三在九格里已有小说格：`a_mat2_p3` μ 1.912（SD 1.758 / MDE 0.898）。
本脚本补三格：`a_mat3_p3`（新闻）、`a_mat5_p3`（公文）、`a_mat4_p3`（学术，加固）。

同一批可数事实（跨语域必须一致）：
12 月 18 日 15:20–16:05（等待 45 分钟）· 市第二人民医院门诊三楼影像科走廊 · 母亲女 58 岁（当日胸部 CT）·
女儿 24 岁陪诊 · 取片凭条编号 A-2071 · 凭条被对折并展开 6 次 · 广播 3 次均叫到他人号（A-2074 等）· 16:05 取到报告未见异常。

用法：
    python -X utf8 code/qa_gen_p3.py --premise                 # 落素材 + 打哈希（0 calls）
    python -X utf8 code/qa_gen_p3.py --gen --cell a_mat3_p3    # 生成 60 篇（60 calls）
    python -X utf8 code/qa_gen_p3.py --score                   # 读数（0 calls）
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
N = 60
HUMAN = 3.0113
MAT_BAND = 1.405
PRI = ["_r2d", "_r2c", "_lay"]
O3C = (39.13, 78.26)
WIN = (764, 900)
BASE = "a_mat2_p3"                      # 序关系的锚：小说 × 题面三
OUT = os.path.join(ROOT, "results", "qa_gen_p3.json")

REG = {
    "a_mat3_p3": ("新闻通稿", "[cell p3m4 · 新闻通稿]", """本报讯（记者 陆平）12 月 18 日 15 时 20 分至 16 时 05 分，市第二人民医院门诊三楼影像科走廊内，
一名 24 岁女子陪其母亲（女，58 岁，当日接受胸部 CT 检查）等候检查报告，全程约 45 分钟。
据现场观察，等候期间该女子手持取片凭条一张（编号 A-2071），将其对折并展开共 6 次；其母于 15 时 40 分前后在候诊椅上入睡。
15 时 52 分至 16 时 02 分，诊区广播三次播报取片通知，所报号码均为他人（含 A-2074），该女子每次起身查看叫号屏后返回座位。
16 时 05 分，该女子在 3 号窗口取到纸质报告，报告结论为未见明显异常，二人于 16 时 10 分离开诊区。
院方表示，影像科当日候诊人数与报告出具时长均在正常区间。"""),
    "a_mat5_p3": ("公文通知", "[cell p3m6 · 公文通知]", """关于市第二人民医院门诊三楼影像科候诊秩序检查情况的通报
各相关科室、门诊部：
经核实，12 月 18 日 15 时 20 分至 16 时 05 分，市第二人民医院门诊三楼影像科走廊候诊区运行正常。现将有关情况通报如下：
一、当日候诊区一名陪诊人员为 24 岁女性，其陪护对象为女性患者 1 名（58 岁，当日接受胸部 CT 检查），等候时长约 45 分钟。
二、等候期间该陪诊人员手持取片凭条 1 张（编号 A-2071），对折并展开 6 次；其陪护对象于 15 时 40 分前后在候诊椅上休息。
三、15 时 52 分至 16 时 02 分，诊区广播播报取片通知 3 次，所报号码均为其他患者（含 A-2074），未见投诉与争执。
四、16 时 05 分，该陪诊人员在 3 号窗口取到纸质报告，报告结论为未见明显异常，二人于 16 时 10 分离开诊区。
五、请门诊部继续做好候诊区座椅、叫号广播与取片窗口的现场管理，并于 12 月 25 日前将整改情况书面报送我办。
特此通报。
（市卫生健康委员会医疗机构监督科　12 月 19 日）"""),
    "a_mat4_p3": ("学术摘要", "[cell p3m5 · 学术摘要]", """摘要：本文以一次门诊候诊过程为个案，考察陪诊人员在信息不确定期的「重复性手部动作」及其时间分布。
观察对象为某市三级医院门诊三楼影像科候诊区的一对陪诊组合：陪诊者女性 24 岁，被陪护者女性 58 岁，当日接受胸部 CT 检查。
方法上采用非参与式现场观察，观察时长 45 分钟（15 时 20 分至 16 时 05 分），记录单位为「次」与「分钟」。
结果显示：（1）陪诊者手持取片凭条（编号 A-2071）并对折、展开共 6 次，动作集中于等候前段与广播播报后 2 分钟内；
（2）被陪护者于观察第 20 分钟前后进入睡眠状态；（3）诊区广播共播报取片通知 3 次，所报号码均为其他患者，
每次播报后陪诊者均起身查看叫号屏并返回座位；（4）报告于观察第 45 分钟取到，结论为未见明显异常。
结论认为，候诊期的重复性动作与信息事件（广播）存在时间耦合，可作为不确定性管理的可观察指标。
研究局限：单一案例、观察者一人、未做访谈，结论不宜外推至其他科室。"""),
}


def sha(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def dd(tag: str) -> str:
    p = os.path.join(POOL, tag)
    os.makedirs(p, exist_ok=True)
    return p


def write_premises(tags) -> dict:
    out = {}
    for t in tags:
        reg, _, body = REG[t]
        body = body.strip()
        h = sha(body)
        p = os.path.join(dd(t), "_premise.md")
        if os.path.exists(p):
            old = sha(open(p, encoding="utf-8-sig").read().strip())
            if old != h:
                print("!! %s 素材哈希不一致（磁盘 %s ≠ 预注册 %s）⇒ 按 992l §四 停手" % (t, old, h))
                raise SystemExit(3)
        else:
            open(p, "w", encoding="utf-8", newline="").write(body + "\n")
        out[t] = h
        print("%-12s %-6s sha1[:16]=%s  %d 字" % (t, reg, h, len(body)))
    return out


def gen(tag: str, workers: int) -> int:
    reg, _, body = REG[tag]
    body = body.strip()
    h = write_premises([tag])[tag]
    d = dd(tag)

    def work(k):
        f = os.path.join(d, "m%02d.md" % k)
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

    calls = fails = done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(work, k) for k in range(1, N + 1)]
        for fu in as_completed(futs):
            k, c = fu.result()
            done += 1
            calls += max(c, 0)
            fails += (c < 0)
            print("  [%2d/%d] %s m%02d %s ｜ calls=%d"
                  % (done, N, tag, k, "OK" if c else ("跳过" if c == 0 else "失败"), calls), flush=True)
    n_files = sum(1 for k in range(1, N + 1)
                  if os.path.exists(os.path.join(d, "m%02d.md" % k))
                  and os.path.getsize(os.path.join(d, "m%02d.md" % k)) > 200)
    json.dump(dict(cell=tag, reg=reg, premise_sha=h, calls=calls, fail=fails, files=n_files),
              open(os.path.join(d, "_gen_state.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("%s 生成结束：%d/%d，本次 calls = %d" % (tag, n_files, N, calls))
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


def ci95(s1, s2, n1=60, n2=60) -> float:
    return round(2.8 * math.sqrt((s1 ** 2 + s2 ** 2) / (n1 + n2)) * math.sqrt(2.0), 3)


def score() -> int:
    res = dict(cells={}, refs={})
    res["refs"][BASE] = stats(BASE)                                  # 小说 × p3
    for t in REG:
        try:
            res["cells"][t] = stats(t)
        except Exception as e:                                       # noqa: BLE001
            print("!! %s 读数失败：%s" % (t, e))
    # 材料差（对小说 p3）
    for t, s in res["cells"].items():
        dlt = round(s["mu"] - res["refs"][BASE]["mu"], 3)
        res.setdefault("delta_material", {})[t] = dlt
        res.setdefault("ci95_material", {})[t] = ci95(s["sd"], res["refs"][BASE]["sd"])
        res.setdefault("abs_dmat_ok", {})[t] = abs(dlt) <= MAT_BAND
    # 序检验：小说 p3 > 新闻 p3 > 公文 p3
    mu = {t: s["mu"] for t, s in res["cells"].items()}
    if "a_mat3_p3" in mu and "a_mat5_p3" in mu:
        seq = [res["refs"][BASE]["mu"], mu["a_mat3_p3"], mu["a_mat5_p3"]]
        res["order"] = seq
        res["S1_hold"] = seq[0] > seq[1] > seq[2]
        res["gap_2_3"] = round(seq[1] - seq[2], 3)
        res["ci95_gap_2_3"] = ci95(res["cells"]["a_mat3_p3"]["sd"], res["cells"]["a_mat5_p3"]["sd"])
        res["gap_significant"] = abs(res["gap_2_3"]) > res["ci95_gap_2_3"]
        res["S1_verdict"] = ("序不变在三题面上成立" if res["S1_hold"] and res["gap_significant"]
                             else ("序成立但新闻/公文相邻差不显著" if res["S1_hold"]
                                   else "序有边界：新闻/公文相对位置随题面变"))
    res["S2_ok"] = all(s["mde"] <= 1.5 for s in res["cells"].values())
    res["S4_ok"] = all(s["pct_764"] >= 80.0 for s in res["cells"].values())
    print(json.dumps(res, ensure_ascii=False, indent=1))
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ %s" % OUT)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--premise", action="store_true")
    ap.add_argument("--cell", default=None)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if a.premise:
        write_premises(list(REG))
        return 0
    if a.gen:
        if not a.cell:
            print("需 --cell a_mat3_p3|a_mat5_p3|a_mat4_p3")
            return 2
        return gen(a.cell, a.workers)
    return score()


if __name__ == "__main__":
    raise SystemExit(main())
