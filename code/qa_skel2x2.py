# -*- coding: utf-8 -*-
"""`plans/716`：**P6 骨架 × 配方 2×2**（`plain` 骨架新生成；`chain` 两格复用已有臂）。

用法：python -X utf8 code/qa_skel2x2.py --scene 1 --n 10 --workers 4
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
import qa_gen_pairglue as PG      # noqa: E402

SKEL_DIR = os.path.join(ROOT, "results", "pool_n19", "_qa_skel_plain")


def skel_path(sc: int, k: int) -> str:
    return os.path.join(SKEL_DIR, "s%dc%02d.skel.txt" % (sc, k))


def make_skel(sc: int, k: int, seed0: int) -> str:
    p = skel_path(sc, k)
    if os.path.exists(p):
        return open(p, encoding="utf-8-sig").read().strip()
    sp, _ = G.prompt_pair(sc, "plain", "base")
    seed = 830000 + sc * 1000 + k + seed0
    txt = None
    for i in range(5):
        try:
            txt, _ = G._call(sp, seed)
            break
        except SystemExit:
            print("  [retry] skel plain s%dc%02d #%d" % (sc, k, i + 1), flush=True)
            time.sleep(65)
    if txt is None:
        raise RuntimeError("skel 生成失败 s%dc%02d" % (sc, k))
    os.makedirs(SKEL_DIR, exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(txt + "\n")
    return txt.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed0", type=int, default=11100)
    a = ap.parse_args()
    sc = a.scene
    tag_base, tag_pg = "a_xp_base", "a_xp_pg"
    for t in (tag_base, tag_pg):
        os.makedirs(os.path.join(ROOT, "results", "pool_n19", t), exist_ok=True)
    t0 = time.time()
    print("[plain 骨架] 确保 %d 个存在" % a.n, flush=True)
    skels = {}
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(make_skel, sc, k, a.seed0): k for k in range(1, a.n + 1)}
        for f in as_completed(futs):
            k = futs[f]
            skels[k] = f.result()
            print("  skel plain s%dc%02d ok（%d 字）" % (sc, k, len(skels[k])), flush=True)
    print("骨架 %.1f 分钟；填充 2×%d 篇" % ((time.time() - t0) / 60.0, len(skels)), flush=True)

    def one(kind, k, skeleton):
        tag = tag_base if kind == "base" else tag_pg
        name = "s%dc%02d" % (sc, k)
        md = os.path.join(ROOT, "results", "pool_n19", tag, name + ".md")
        if os.path.exists(md):
            return (tag, name, G.CJK(open(md, encoding="utf-8-sig").read()), True)
        if kind == "base":
            _, fp = G.prompt_pair(sc, "plain", "base")
            prompt = fp.replace("@@BEATS@@", skeleton)
        else:
            prompt = PG.build_prompt(sc, "plain", "base", skeleton)
        seed = 830000 + sc * 1000 + k + a.seed0 + (0 if kind == "base" else 13)
        txt = None
        for i in range(5):
            try:
                txt, _ = G._call(prompt, seed)
                break
            except SystemExit:
                print("  [retry] %s #%d" % (name, i + 1), flush=True)
                time.sleep(65)
        if txt is None:
            raise RuntimeError("失败 %s" % name)
        with open(md, "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
        with open(md + ".meta.json", "w", encoding="utf-8") as fh:
            json.dump({"file": name + ".md", "tag": tag, "skel": "plain",
                       "pairglue": kind == "pg",
                       "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")},
                      fh, ensure_ascii=False, indent=1)
        return (tag, name, G.CJK(txt), False)

    jobs = []
    for k, sk in skels.items():
        jobs.append(("base", k, sk))
        jobs.append(("pg", k, sk))
    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one, kind, k, sk): (kind, k) for kind, k, sk in jobs}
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
