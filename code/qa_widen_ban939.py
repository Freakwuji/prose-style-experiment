# -*- coding: utf-8 -*-
"""`plans/939`：**禁词扩写 + 字数缓冲（880 字）**，同篇四方对照 base / `_r2` / `_r2b` / `_r2c`。

与 `plans/937` 的唯一差别：提示词里的目标字数 830 → **880**；
外加**一次**短稿定向补扩（`pipe+scrub` 后 <764 字者）。产物写 `m%%02d_r2c.md`。

用法：
    python -X utf8 code/qa_widen_ban939.py --dry
    python -X utf8 code/qa_widen_ban939.py --workers 1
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

import qa_adaptive as AD              # noqa: E402
import gen_pool_n19 as G              # noqa: E402
from qa_widen_ban937 import WIDEN_BAN, measure, paired, POOL   # noqa: E402
from qa_banscrub import scrub         # noqa: E402

PROMPT880 = WIDEN_BAN.replace("830", "880")


def delivery(raw: str):
    """交付口径 = `scrub(pipe(raw))`，与 `plans/937` / `qa_run912` 完全一致。"""
    return measure(scrub(AD.pipe(raw))[0])
CELLS = ["a_m2_p1m2", "a_m2_p2m3"]
RESCUE = "（当前只有 %d 字，太短。请在不新增情节与人物的前提下把正文写到 **800–860 字**，其余要求完全不变，只输出正文。）\n\n"


def gen(path_out: str, prompt: str) -> int:
    if os.path.exists(path_out) and os.path.getsize(path_out) > 200:
        return 0
    for _ in range(4):
        try:
            txt, _ = G._call(prompt, 919000 + abs(hash(path_out)) % 997, min_len=500)
            txt = (txt or "").strip()
            m = delivery(txt)
            if m["cjk"] >= 500:
                open(path_out, "w", encoding="utf-8").write(txt + "\n")
                return 1
        except Exception as e:                       # noqa: BLE001
            print("  !! %s %s" % (os.path.basename(path_out), type(e).__name__), flush=True)
            time.sleep(68)
    return -1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    jobs = []
    for tag in CELLS:
        d = os.path.join(POOL, tag)
        prem = open(os.path.join(d, "_premise.md"), encoding="utf-8").read().strip()
        picked = [k for k in range(1, 61)
                  if os.path.exists(os.path.join(d, "m%02d_r2b.md" % k))][:a.n]
        print("%s：取 _r2b 已存在的 %d 篇" % (tag, len(picked)))
        jobs += [(tag, k, prem) for k in picked]
    print("首轮 %d 篇；目标字数 880；补扩上限 20 ⇒ 预算 ≤80 calls" % len(jobs))
    if a.dry:
        print("\n提示词与 937 的唯一差异行：\n" + PROMPT880.split("\n")[0][:150])
        return

    calls = 0
    def one(job):
        tag, k, prem = job
        d = os.path.join(POOL, tag)
        t0 = AD.pipe(open(os.path.join(d, "m%02d.md" % k), encoding="utf-8-sig").read().strip())
        return tag, k, gen(os.path.join(d, "m%02d_r2c.md" % k), PROMPT880 % prem + "\n\n" + t0)

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for fu in as_completed([ex.submit(one, j) for j in jobs]):
            tag, k, r = fu.result()
            calls += max(r, 0)

    # 短稿定向补扩（最多 1 次）
    short = []
    for tag in CELLS:
        d = os.path.join(POOL, tag)
        for k in range(1, 61):
            f = os.path.join(d, "m%02d_r2c.md" % k)
            if os.path.exists(f) and os.path.getsize(f) > 200:
                m = delivery(open(f, encoding="utf-8-sig").read().strip())
                if m["cjk"] < 764:
                    short.append((tag, k, m["cjk"]))
    print("首轮后短于 764 字：%d 篇 ⇒ 定向补扩" % len(short))
    for tag, k, n0 in short[:20]:
        d = os.path.join(POOL, tag)
        f = os.path.join(d, "m%02d_r2c.md" % k)
        cur = open(f, encoding="utf-8-sig").read().strip()
        prem = open(os.path.join(d, "_premise.md"), encoding="utf-8").read().strip()
        # 补扩必须携带**完整**提示词（含禁词硬约束），只追加字数指令
        body = PROMPT880 % prem
        parts = body.split("\n\n", 1)
        prompt = parts[0] + "\n\n" + (RESCUE % n0) + (parts[1] if len(parts) > 1 else "") + cur
        txt, _ = G._call(prompt, 919500 + k, min_len=500)
        txt = (txt or "").strip()
        if txt and delivery(txt)["cjk"] > n0:
            open(f, "w", encoding="utf-8").write(txt + "\n")
            calls += 1
        time.sleep(2)

    print("\n" + "=" * 92)
    print("同篇四方对照（base / `_r2` 无禁词 / `_r2b` 禁词830 / `_r2c` 禁词880+补扩）")
    print("=" * 92)
    key = {"base": "m%02d.md", "_r2": "m%02d_r2.md", "_r2b": "m%02d_r2b.md", "_r2c": "m%02d_r2c.md"}
    data = {s: [] for s in key}
    for tag in CELLS:
        d = os.path.join(POOL, tag)
        for k in range(1, 61):
            if not all(os.path.exists(os.path.join(d, key[s] % k)) for s in key):
                continue
            for s in key:
                raw = open(os.path.join(d, key[s] % k), encoding="utf-8-sig").read().strip()
                data[s].append(delivery(raw))
    n = len(data["_r2c"])
    print("n = %d 篇" % n)
    print("%-6s %8s %10s %8s %8s %8s %8s" % ("稿", "套话", "×人类3.011", "汉字μ", "SD", "落窗%", "短/长"))
    for s in key:
        cl = [x["cliche"] for x in data[s]]
        cn = [x["cjk"] for x in data[s]]
        print("%-6s %8.3f %10.2f %8.1f %8.1f %8.1f %5d/%d" %
              (s, st.mean(cl), st.mean(cl) / 3.0113, st.mean(cn), st.stdev(cn),
               100.0 * sum(x["win"] for x in data[s]) / n,
               sum(1 for x in cn if x < 764), sum(1 for x in cn if x > 809)))

    d_c = paired([x["cliche"] for x in data["_r2b"]], [x["cliche"] for x in data["_r2c"]])
    d_n = paired([x["cjk"] for x in data["_r2b"]], [x["cjk"] for x in data["_r2c"]])
    win_c = 100.0 * sum(x["win"] for x in data["_r2c"]) / n
    cl_c = st.mean([x["cliche"] for x in data["_r2c"]])
    nshort = sum(1 for x in data["_r2c"] if x["cjk"] < 764)
    nlong = sum(1 for x in data["_r2c"] if x["cjk"] > 809)
    print("\nP1 落窗率 `_r2c` = %.1f%%（判据 ≥88%%）⇒ %s" % (win_c, "成立" if win_c >= 88.0 else "**不成立**"))
    print("P2 套话 `_r2c` = %.3f（判据 ≤1.6）⇒ %s" % (cl_c, "成立" if cl_c <= 1.6 else "**不成立**"))
    print("P3 短于764 = %d 篇（≤4）、超长 = %d 篇（≤2）⇒ %s" %
          (nshort, nlong, "成立" if nshort <= 4 and nlong <= 2 else "**不成立**"))
    print("P4 配对 Δ(`_r2c`−`_r2b`)：套话 %+.3f（MDE %.3f）｜汉字 %+.1f（MDE %.1f）"
          % (d_c["mean"], d_c["mde"], d_n["mean"], d_n["mde"]))
    ok = win_c >= 88.0 and cl_c <= 1.6
    print("总判：**%s**" % ("禁词扩写的套话代价**可消除** ⇒ 配方升级" if ok else "**维持「未能证明」**"))
    print("calls = %d（预算 ≤80）" % calls)
    out = dict(n=n, calls=calls,
               cliche={s: round(st.mean([x["cliche"] for x in data[s]]), 4) for s in key},
               cjk={s: round(st.mean([x["cjk"] for x in data[s]]), 1) for s in key},
               win={s: round(100.0 * sum(x["win"] for x in data[s]) / n, 1) for s in key},
               short_c=nshort, long_c=nlong, d_cliche=d_c, d_cjk=d_n,
               P1=win_c >= 88.0, P2=cl_c <= 1.6, P3=nshort <= 4 and nlong <= 2,
               verdict="removable" if ok else "not_proven")
    p = os.path.join(ROOT, "results", "qa_widen_ban939.json")
    open(p, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, indent=1))
    print("→", p)


if __name__ == "__main__":
    main()
