# -*- coding: utf-8 -*-
"""`plans/714`：**跨场景迁移**——场景 2 上重做 `base` vs `pairglue`。

用法：python -X utf8 code/qa_xscene.py --scene 2 --n 10 --workers 4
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

import gen_pool_n19 as G          # noqa: E402
import qa_gen_len as GL           # noqa: E402
import qa_gen_pairglue as PG      # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=2)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed0", type=int, default=10900)
    a = ap.parse_args()
    sc = a.scene
    tag_base = "a_x%dbase" % sc
    tag_pg = "a_x%dpg" % sc
    for t in (tag_base, tag_pg):
        os.makedirs(os.path.join(ROOT, "results", "pool_n19", t), exist_ok=True)
    t0 = time.time()
    print("[场景 %d] 先确保 %d 个骨架存在" % (sc, a.n), flush=True)
    skels = {}
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(GL.make_skeleton, sc, k, "chain", "base", a.seed0): k
                for k in range(1, a.n + 1)}
        for f in as_completed(futs):
            k = futs[f]
            skels[k] = f.result()
            print("  skel s%dc%02d ok（%d 字）" % (sc, k, len(skels[k])), flush=True)
    print("骨架完成 %.1f 分钟；开始填充 2×%d 篇" % ((time.time() - t0) / 60.0, len(skels)), flush=True)

    def one_base(k, skeleton):
        name = "s%dc%02d" % (sc, k)
        md = os.path.join(ROOT, "results", "pool_n19", tag_base, name + ".md")
        if os.path.exists(md):
            return (tag_base, name, G.CJK(open(md, encoding="utf-8-sig").read()), True)
        _, fp = G.prompt_pair(sc, "chain", "base")
        seed = 830000 + sc * 1000 + k + a.seed0
        txt = None
        for i in range(5):
            try:
                txt, _ = G._call(fp.replace("@@BEATS@@", skeleton), seed)
                break
            except SystemExit:
                print("  [retry] %s #%d" % (name, i + 1), flush=True)
                time.sleep(65)
        if txt is None:
            raise RuntimeError("失败 %s" % name)
        with open(md, "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
        with open(md + ".meta.json", "w", encoding="utf-8") as fh:
            json.dump({"file": name + ".md", "tag": tag_base, "scene": sc,
                       "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")},
                      fh, ensure_ascii=False, indent=1)
        return (tag_base, name, G.CJK(txt), False)

    def one_pg(k, skeleton):
        name = "s%dc%02d" % (sc, k)
        md = os.path.join(ROOT, "results", "pool_n19", tag_pg, name + ".md")
        if os.path.exists(md):
            return (tag_pg, name, G.CJK(open(md, encoding="utf-8-sig").read()), True)
        fp = PG.build_prompt(sc, "chain", "base", skeleton)
        seed = 830000 + sc * 1000 + k + a.seed0 + 11
        txt = None
        for i in range(5):
            try:
                txt, _ = G._call(fp, seed)
                break
            except SystemExit:
                print("  [retry] %s #%d" % (name, i + 1), flush=True)
                time.sleep(65)
        if txt is None:
            raise RuntimeError("失败 %s" % name)
        with open(md, "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
        with open(md + ".meta.json", "w", encoding="utf-8") as fh:
            json.dump({"file": name + ".md", "tag": tag_pg, "scene": sc, "pairglue": True,
                       "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")},
                      fh, ensure_ascii=False, indent=1)
        return (tag_pg, name, G.CJK(txt), False)

    jobs = []
    for k, sk in skels.items():
        jobs.append(("base", k, sk))
        jobs.append(("pg", k, sk))
    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {}
        for kind, k, sk in jobs:
            fn = one_base if kind == "base" else one_pg
            futs[ex.submit(fn, k, sk)] = (kind, k)
        for f in as_completed(futs):
            kind, k = futs[f]
            try:
                tag, name, cjk, skipped = f.result()
            except Exception as e:                  # noqa: BLE001
                print("[ERR] %s s%dc%02d %s: %s" % (kind, sc, k, type(e).__name__, e), flush=True)
                continue
            done += 1
            print("  [%2d/%2d] %-10s %-9s %4d 汉字%s" % (done, len(jobs), tag, name, cjk,
                                                        "（已存在）" if skipped else ""), flush=True)
    print("完成 %d 份（%.1f 分钟）" % (done, (time.time() - t0) / 60.0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
