# -*- coding: utf-8 -*-
"""`plans/710`：**字数目标抬到「900 字左右，不少于 850」**（补偿欠冲 ~90 字）+ 句对硬约束。

复用 `plans/676` 的 30 个骨架（骨架 0 calls），只跑填充 30 calls。不改 `gen_pool_n19.py`。
用法：python -X utf8 code/qa_gen_pairglue_hi.py --n 30 --scenes 1 --workers 4
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G   # noqa: E402
import qa_gen_len as GL    # noqa: E402
import qa_gen_pairglue as PG   # noqa: E402

OLD = "全文约 1200 汉字"
NEW = "全文 900 字左右，不少于 850 字"
OLD2 = "写一段约 1200 字的中文科幻小说片段"
NEW2 = "写一段 900 字左右、不少于 850 字的中文科幻小说片段"
TAG = "a_pairglue_hi"


def build_prompt(sc: int, skel: str, fill: str, skeleton: str) -> str:
    p = PG.build_prompt(sc, skel, fill, skeleton)   # 已含句对硬约束
    if OLD not in p and NEW not in p:
        raise SystemExit("长度行没找到")
    p = p.replace(OLD, NEW)
    p = p.replace(OLD2, NEW2)
    return p


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--scenes", default="1")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--skel", default="chain")
    ap.add_argument("--fill", default="base")
    ap.add_argument("--seed0", type=int, default=10700)
    a = ap.parse_args()
    scenes = [int(x) for x in a.scenes.split(",") if x.strip()]
    out = os.path.join(ROOT, "results", "pool_n19", TAG)
    os.makedirs(out, exist_ok=True)
    jobs = []
    for sc in scenes:
        for k in range(1, a.n + 1):
            sp = GL._skel_path(sc, k)
            if not os.path.exists(sp):
                print("!! 缺骨架 %s" % sp)
                return 2
            jobs.append((sc, k, open(sp, encoding="utf-8-sig").read().strip()))
    print("[%s] 待生成 %d 份（骨架复用），并发 %d" % (TAG, len(jobs), a.workers), flush=True)
    t0 = time.time()

    def one(sc, k, skeleton):
        name = "s%dc%02d" % (sc, k)
        md = os.path.join(out, name + ".md")
        if os.path.exists(md):
            return dict(file=name, n_cjk=G.CJK(open(md, encoding="utf-8-sig").read()), skipped=True)
        fp = build_prompt(sc, a.skel, a.fill, skeleton)
        seed = 830000 + sc * 1000 + k + a.seed0
        txt = None
        for i in range(5):
            try:
                txt, _ = G._call(fp, seed)
                break
            except SystemExit:
                print("  [retry] %s #%d" % (name, i + 1), flush=True)
                time.sleep(65)
        if txt is None:
            raise RuntimeError("生成失败 %s" % name)
        with open(md, "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
        meta = {"file": name + ".md", "tag": TAG, "skel": a.skel, "fill": a.fill,
                "pairglue": True, "len_line": NEW, "n_cjk": G.CJK(txt),
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")}
        with open(md + ".meta.json", "w", encoding="utf-8") as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=1)
        return meta

    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one, sc, k, sk): (sc, k) for sc, k, sk in jobs}
        for f in as_completed(futs):
            sc, k = futs[f]
            try:
                m = f.result()
            except Exception as e:                  # noqa: BLE001
                print("[ERR] s%dc%02d %s: %s" % (sc, k, type(e).__name__, e), flush=True)
                continue
            done += 1
            print("  [%2d/%2d] %-10s %4d 汉字" % (done, len(jobs), m["file"], m["n_cjk"]), flush=True)
    print("完成 %d 份（%.1f 分钟）" % (done, (time.time() - t0) / 60.0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
