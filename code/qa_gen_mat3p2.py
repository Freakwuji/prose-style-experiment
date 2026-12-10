# -*- coding: utf-8 -*-
"""`plans/986l`（预注册）→ `plans/987l`（结果）：**`a_mat3_p2` = 新闻通稿语域 × 第二题面**。

唯一目的：判 `A625` 测到的**结构比 0.17** 是公文体地板现象还是低套话语域的共性。
新闻通稿 μ≈0.78（离地板远），公文通知 μ=0.278（贴地板）。

    Δ_材料 = μ(a_mat3_p2) − μ(a_mat2_p2)      只变素材文体（同为题面二）
    Δ_题面 = μ(a_mat3_p2) − μ(a_mat3_p1)      只变题面（同为新闻通稿）

用法：
    python -X utf8 code/qa_gen_mat3p2.py --premise          # 落素材 + 打哈希（0 calls）
    python -X utf8 code/qa_gen_mat3p2.py --gen --workers 2  # 生成（60 calls）
    python -X utf8 code/qa_gen_mat3p2.py --score            # 读数（0 calls）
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
CELL = "a_mat3_p2"
N = 60
OUT = os.path.join(ROOT, "results", "qa_gen_mat3p2.json")

# 预注册 §二：新闻通稿语域的题面二（手写，落盘即冻结；格式与 a_mat3_p1 逐项对齐）
PREMISE = """[cell p2m4 · 新闻通稿]
本报讯（记者 陆平）12 月 18 日 19 时 05 分许，位于城西文昌路 117 号的一处出租房屋完成退租交接后，
承租男子（29 岁）返回该处取回遗留物品。
据现场查验记录，该房屋退租时已腾空，室内无人认领物品 1 件，为绿萝 1 盆，当日已交由片区管理站暂存。
墙面遗留钉孔共 11 处，集中于北侧卧室与客厅南墙，孔径一致。承租人于 19 时 06 分至 19 时 26 分
对室内地面与窗台进行擦拭，累计约 20 分钟，随后离开，未取走上述绿植，亦未就钉孔修复事项提出申请。
房屋复原与遗留物品处理情况将由片区管理站于 12 月 25 日前书面报送。"""

PRI = ["_r2d", "_r2c", "_lay"]
HUMAN = 3.0113
MAT_BAND = 1.405
REF_A = "a_mat2_p2"          # 同题面二、不同材料
REF_B = "a_mat3_p1"          # 同材料、不同题面
O3C = (39.13, 78.26)
WIN = (764, 900)


def d() -> str:
    p = os.path.join(POOL, CELL)
    os.makedirs(p, exist_ok=True)
    return p


def premise_path() -> str:
    return os.path.join(d(), "_premise.md")


def sha(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def write_premise() -> str:
    p = premise_path()
    h = sha(PREMISE)
    if os.path.exists(p):
        old = open(p, encoding="utf-8-sig").read().strip()
        if sha(old) != h:
            print("!! 素材哈希不一致（磁盘 %s ≠ 预注册 %s）⇒ 按预注册 §五.3 停手" % (sha(old), h))
            raise SystemExit(3)
    else:
        open(p, "w", encoding="utf-8", newline="").write(PREMISE.strip() + "\n")
    print("素材已就位：sha1[:16] = %s，%d 字" % (h, len(PREMISE)))
    return h


def gen(workers: int) -> int:
    h = write_premise()
    dd = d()
    state = dict(cell=CELL, premise_sha=h)

    def work(k):
        f = os.path.join(dd, "m%02d.md" % k)
        if os.path.exists(f) and os.path.getsize(f) > 200:
            return k, 0
        for attempt in range(4):
            try:
                t = MV.one(PREMISE, k, 1200, "")
                open(f, "w", encoding="utf-8", newline="").write(t + "\n")
                return k, 1
            except BaseException as e:                # noqa: BLE001 含 SystemExit
                print("  m%02d 第 %d 次失败：%s" % (k, attempt + 1, type(e).__name__), flush=True)
                time.sleep(68)
        return k, -1

    done = calls = fails = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(work, k) for k in range(1, N + 1)]
        for fu in as_completed(futs):
            k, c = fu.result()
            done += 1
            calls += max(c, 0)
            fails += (c < 0)
            print("  [%2d/%d] m%02d %s ｜ calls=%d" % (done, N, k, "OK" if c else ("跳过" if c == 0 else "失败"), calls), flush=True)
    state.update(calls=calls, fail=fails,
                 files=sum(1 for k in range(1, N + 1)
                           if os.path.exists(os.path.join(dd, "m%02d.md" % k))
                           and os.path.getsize(os.path.join(dd, "m%02d.md" % k)) > 200))
    json.dump(state, open(os.path.join(dd, "_gen_state.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("生成结束：成稿 %d/%d，本次 calls = %d" % (state["files"], N, calls))
    return 0


def ok(p: str) -> bool:
    return os.path.exists(p) and os.path.getsize(p) > 200


def pick(tag: str, k: int) -> str | None:
    dd = os.path.join(POOL, tag)
    base = os.path.join(dd, "m%02d.md" % k)
    if not ok(base):
        return None
    for s in PRI:
        f = os.path.join(dd, "m%02d%s.md" % (k, s))
        if ok(f):
            return f
    return base


def cell_stats(tag: str) -> dict:
    import band_twoside as BS
    mus, cjk = [], []
    c3z = o3 = win = n764 = 0
    for k in range(1, N + 1):
        p = pick(tag, k)
        if not p:
            continue
        raw = open(p, encoding="utf-8-sig").read().strip()
        piped = AD.pipe(raw)
        if len(piped) >= 764:
            n764 += 1
        t = scrub(piped)[0]
        mus.append(measure(t)["cliche"])
        n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
        cjk.append(n)
        f = BS.feat(t)
        c3z += (f["C3"] == 0)
        o3 += (O3C[0] <= f["O3c"] <= O3C[1])
        win += (WIN[0] <= n <= WIN[1])
    m = len(mus)
    mu, sd = st.mean(mus), (st.stdev(mus) if m > 1 else float("nan"))
    return dict(n=m, mu=round(mu, 3), sd=round(sd, 3),
                mde=round(2.8 * sd * math.sqrt(2.0 / m), 3) if m > 1 else None,
                ratio=round(mu / HUMAN, 3),
                pct_764=round(100.0 * n764 / m, 1),
                c3_zero=round(100.0 * c3z / m, 1),
                o3c_in=round(100.0 * o3 / m, 1),
                len_win=round(100.0 * win / m, 1),
                cjk_mean=round(st.mean(cjk), 1), cjk_min=min(cjk), cjk_max=max(cjk))


def ci95(s1: float, s2: float, n1: int = 60, n2: int = 60) -> float:
    return round(2.8 * math.sqrt((s1 ** 2 + s2 ** 2) / (n1 + n2)) * math.sqrt(2.0), 3)


def score() -> int:
    res = dict(cell=CELL, cells={})
    for tag in [CELL, REF_A, REF_B]:
        try:
            res["cells"][tag] = cell_stats(tag)
        except FileNotFoundError:
            print("!! %s 缺文件，跳过" % tag)
    c = res["cells"].get(CELL)
    if c:
        for label, ref in (("material", REF_A), ("premise", REF_B)):
            r = res["cells"].get(ref)
            if not r:
                continue
            dlt = round(c["mu"] - r["mu"], 3)
            res["delta_" + label] = dlt
            res["ci95_" + label] = ci95(c["sd"], r["sd"])
            res["ci_contains_0_" + label] = abs(dlt) <= ci95(c["sd"], r["sd"])
        if res.get("delta_material"):
            res["structure_ratio"] = round(abs(res["delta_premise"]) / abs(res["delta_material"]), 2)
            if res.get("ci_contains_0_premise"):
                res["verdict"] = "低套话语域共性（题面效应 CI 含 0）"
            elif res["structure_ratio"] >= 1.0:
                res["verdict"] = "公文体地板现象（题面效应 CI 不含 0 且结构比 ≥1）"
            else:
                res["verdict"] = "被压缩但未消失（CI 不含 0 但结构比 <1）"
        res["C3_ok"] = abs(res.get("delta_material", 9e9)) <= MAT_BAND
        res["C4_ok"] = bool(c["mde"] and c["mde"] <= 1.5)
        res["C1_ok"] = bool(c["pct_764"] >= 80.0)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ %s" % OUT)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--premise", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if a.premise:
        write_premise()
        return 0
    if a.gen:
        return gen(a.workers)
    return score()


if __name__ == "__main__":
    raise SystemExit(main())
