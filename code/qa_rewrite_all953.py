# -*- coding: utf-8 -*-
"""`plans/953`：**全篇禁词改写（scope=all）**在 `p3m2` / `p3m3` 两格上的功效复测。

与 `_r2c` 的唯一差别 = **改写范围**（提示词逐字复用 `PROMPT880`，度量逐字复用 `delivery()`）。
产物 `m_kk_r2d.md`，不覆盖任何旧文件。

用法：
    python -X utf8 code/qa_rewrite_all953.py --dry
    python -X utf8 code/qa_rewrite_all953.py --workers 2
    python -X utf8 code/qa_rewrite_all953.py --report      # 0 calls 复算
"""
from __future__ import annotations

import argparse
import json
import os
import statistics as st
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G              # noqa: E402
import qa_adaptive as AD              # noqa: E402
from qa_widen_ban939 import PROMPT880, RESCUE, delivery   # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
OUT = os.path.join(ROOT, "results", "qa_rewrite_all953.json")
REF = os.path.join(ROOT, "results", "qa_widen_pool946.json")
HUM = 3.0113
CELLS = ["a_m2_p3m2", "a_m2_p3m3"]
VCELLS = ["a_mat2_p1", "a_m2_p2m2"]
RESCUE_CAP = 10


def rd(p):
    return open(p, encoding="utf-8-sig").read().strip()


def ok(p):
    return os.path.exists(p) and os.path.getsize(p) > 200


def gen(path_out, prompt, salt):
    if ok(path_out):
        return 0
    for _ in range(4):
        try:
            txt, _ = G._call(prompt, salt + abs(hash(path_out)) % 991, min_len=500)
            txt = (txt or "").strip()
            if txt and delivery(txt)["cjk"] >= 500:
                open(path_out, "w", encoding="utf-8").write(txt + "\n")
                return 1
        except Exception as e:                                    # noqa: BLE001
            print("  !! %s %s" % (os.path.basename(path_out), type(e).__name__), flush=True)
            time.sleep(68)
    return -1


def gen_force(path_out, prompt, cur):
    for _ in range(3):
        try:
            txt, _ = G._call(prompt, 953500 + abs(hash(path_out)) % 977, min_len=500)
            txt = (txt or "").strip()
            if txt:
                m = delivery(txt)
                if m["cjk"] > cur["cjk"]:
                    open(path_out, "w", encoding="utf-8").write(txt + "\n")
                    return 1
        except Exception as e:                                    # noqa: BLE001
            print("  !! rescue %s %s" % (os.path.basename(path_out), type(e).__name__), flush=True)
            time.sleep(68)
    return -1


def per_piece(tag):
    """逐篇两口径读数：prev = scope=short（有 _r2c 用之，否则原稿）；new = scope=all（有 _r2d 用之）。"""
    d = os.path.join(POOL, tag)
    prem = rd(os.path.join(d, "_premise.md"))
    rows = []
    for k in range(1, 61):
        f1 = os.path.join(d, "m%02d.md" % k)
        if not ok(f1):
            continue
        f2 = os.path.join(d, "m%02d_r2c.md" % k)
        f3 = os.path.join(d, "m%02d_r2d.md" % k)
        prev = delivery(rd(f2) if ok(f2) else rd(f1))
        rows.append(dict(k=k, has_c=ok(f2), has_d=ok(f3), prev=prev,
                         new=delivery(rd(f3)) if ok(f3) else None,
                         allscope=delivery(rd(f3)) if ok(f3) else prev,
                         prem=prem, base=rd(f1)))
    return rows


def agg(ms):
    c = [m["cliche"] for m in ms]
    n = len(c)
    sd = st.stdev(c) if n > 1 else 0.0
    return dict(n=n, mu=st.mean(c), sd=sd, mde=2.8 * sd * (2.0 / n) ** 0.5,
                sw=100.0 * sum(1 for m in ms if m["win"]) / n,
                ok764=100.0 * sum(1 for m in ms if 764 <= m["cjk"] <= 900) / n,
                short=100.0 * sum(1 for m in ms if m["cjk"] < 764) / n,
                cjk=st.mean(m["cjk"] for m in ms))


def report(calls=0, rescued=0):
    ref = json.load(open(REF, encoding="utf-8"))["cells"]
    print("=" * 104)
    print("V0 口径自检（复算 `_r2c` 协议下的 μ 与 plans/948 已存读数比）")
    v0 = True
    for tag in VCELLS:
        cur = agg([r["prev"] for r in per_piece(tag)])
        d = abs(cur["mu"] - ref[tag]["mu"])
        v0 = v0 and d <= 0.05
        print("  %-12s 复算 %.3f  已存 %.3f  |Δ| %.4f ⇒ %s" %
              (tag, cur["mu"], ref[tag]["mu"], d, "✅" if d <= 0.05 else "❌"))
    out = {"cells": {}, "V0": v0, "calls": calls, "rescued": rescued}
    allok = True
    for tag in CELLS:
        rows = per_piece(tag)
        prev = [r["prev"] for r in rows]
        have = [r for r in rows if r["new"]]
        new = [r["allscope"] for r in rows]
        A, B = agg(prev), agg(new)
        cov = 100.0 * sum(1 for r in rows if r["has_c"] or r["has_d"]) / len(rows)
        cov_d = 100.0 * sum(1 for r in rows if r["has_d"]) / len(rows)
        dif = [r["new"]["cliche"] - r["prev"]["cliche"] for r in have]
        dwin = [r["new"]["win"] - r["prev"]["win"] for r in have]
        sd_d = st.stdev(dif) if len(dif) > 1 else 0.0
        pmde = 2.8 * sd_d / len(dif) ** 0.5
        v1, v2 = cov >= 95.0, (B["mu"] <= 2.00 and B["sd"] <= 1.30 and B["mde"] <= 0.90)
        v4, v5 = B["ok764"] >= A["ok764"] - 2.0, B["short"] <= 15.0
        allok = allok and v1 and v2 and v4
        print("\n" + "-" * 104)
        print("%s ｜ V1 禁词改写覆盖率(_r2c∪_r2d) %.1f%%（%d/%d）其中 _r2d %.1f%% ⇒ V1 %s"
              % (tag, cov, sum(1 for r in rows if r["has_c"] or r["has_d"]), len(rows), cov_d,
                 "✅" if v1 else "❌"))
        print("  %-14s %8s %8s %8s %8s %8s %8s" % ("口径", "μ套话", "SD", "MDE", "∧%", "764-900%", "汉字"))
        for nm, x in (("scope=short", A), ("scope=all", B)):
            print("  %-14s %8.3f %8.3f %8.3f %8.1f %8.1f %8.1f" %
                  (nm, x["mu"], x["sd"], x["mde"], x["sw"], x["ok764"], x["cjk"]))
        print("  对人类 %.3f ⇒ short %.2f× → all %.2f× ｜ V2（μ≤2.00∧SD≤1.30∧MDE≤0.90）%s"
              % (HUM, A["mu"] / HUM, B["mu"] / HUM, "✅" if v2 else "❌"))
        print("  V3 同篇配对 n=%d：Δ套话 %+.3f（配对 MDE %.3f ⇒ %s）、Δ∧ %+.1fpp、Δ汉字 %+.1f" %
              (len(dif), st.mean(dif), pmde,
               "超 MDE" if abs(st.mean(dif)) > pmde else "未超 MDE",
               100.0 * st.mean(dwin), st.mean(r["new"]["cjk"] - r["prev"]["cjk"] for r in have)))
        print("  V4 合规 %.1f%% → %.1f%%（容差 -2pp）%s ｜ V5 短于764 %.1f%% → %.1f%% %s" %
              (A["ok764"], B["ok764"], "✅" if v4 else "❌", A["short"], B["short"], "✅" if v5 else "❌"))
        out["cells"][tag] = dict(cov=round(cov, 2), prev=A, new=B, n=len(dif),
                                 d_cliche=round(st.mean(dif), 4), pmde=round(pmde, 4),
                                 d_win=round(100.0 * st.mean(dwin), 2),
                                 d_cjk=round(st.mean(r["new"]["cjk"] - r["prev"]["cjk"] for r in have), 2),
                                 V1=v1, V2=v2, V4=v4, V5=v5)
    print("\n" + "=" * 104)
    print("V0 %s ∧ 各格 V1 %s ∧ V2 %s ∧ V4 %s ⇒ %s ｜ 用量 %d/92 calls（补扩 %d）" %
          ("✅" if v0 else "❌", "✅" if all(c["V1"] for c in out["cells"].values()) else "❌",
           "✅" if all(c["V2"] for c in out["cells"].values()) else "❌",
           "✅" if all(c["V4"] for c in out["cells"].values()) else "❌",
           "**高套话格位可用全篇禁词改写修复 ⇒ 永久限制改述为范围问题**" if (v0 and allok)
           else "**全篇改写也无法压进判据 ⇒ 限制确为题面 p3 结构性**", calls, rescued))
    out["pass"] = bool(v0 and allok)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ results/qa_rewrite_all953.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    if a.report:
        report()
        return
    todo = []
    for tag in CELLS:
        d = os.path.join(POOL, tag)
        prem = rd(os.path.join(d, "_premise.md"))
        for k in range(1, 61):
            f1, f2 = os.path.join(d, "m%02d.md" % k), os.path.join(d, "m%02d_r2c.md" % k)
            f3 = os.path.join(d, "m%02d_r2d.md" % k)
            # 范围 = 从未被禁词改写过的篇（已有 _r2c 者已改，不重复花钱）⇒ 预算 82 篇
            if ok(f1) and not ok(f2) and not ok(f3):
                todo.append((tag, k, PROMPT880 % prem + "\n\n" + AD.pipe(rd(f1))))
    print("待改写 %d 篇（首轮 ≤82）＋ 补扩 ≤%d ⇒ 上限 %d calls" % (len(todo), RESCUE_CAP, len(todo) + RESCUE_CAP))
    if a.dry:
        for t in todo[:3]:
            print("  ", t[0], t[1], len(t[2]))
        return
    calls = 0

    def one(job):
        tag, k, prem = job
        return gen(os.path.join(POOL, tag, "m%02d_r2d.md" % k), prem, 953000 + k * 7)

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for idx, fu in enumerate(as_completed([ex.submit(one, j) for j in todo]), 1):
            calls += max(fu.result(), 0)
            if idx % 10 == 0:
                print("  %d/%d（calls %d）" % (idx, len(todo), calls), flush=True)
    rescued = 0
    for tag in CELLS:
        d = os.path.join(POOL, tag)
        prem = rd(os.path.join(d, "_premise.md"))
        for k in range(1, 61):
            if rescued >= RESCUE_CAP:
                break
            f3 = os.path.join(d, "m%02d_r2d.md" % k)
            if not ok(f3):
                continue
            body = rd(f3)
            cur = delivery(body)
            if cur["cjk"] >= 764:
                continue
            head, _, rest = (PROMPT880 % prem).partition("\n\n")
            if gen_force(f3, head + "\n\n" + (RESCUE % cur["cjk"]) + rest + "\n\n" + body, cur) > 0:
                calls += 1
                rescued += 1
    print("补扩 %d 篇，累计 calls %d" % (rescued, calls))
    report(calls=calls, rescued=rescued)


if __name__ == "__main__":
    main()
