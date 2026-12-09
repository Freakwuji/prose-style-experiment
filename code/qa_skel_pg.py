# -*- coding: utf-8 -*-
"""`plans/718`：任意骨架 × **句对硬约束**（单臂）。

用法：python -X utf8 code/qa_skel_pg.py --skel state --n 10 --tag a_state_pg --workers 4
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skel", default="state")
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--tag", default="")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed0", type=int, default=11300)
    a = ap.parse_args()
    sc, skel = a.scene, a.skel
    tag = a.tag or ("a_%s_pg" % skel)
    sd = os.path.join(ROOT, "results", "pool_n19", "_qa_skel_%s" % skel)
    out = os.path.join(ROOT, "results", "pool_n19", tag)
    os.makedirs(sd, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    t0 = time.time()

    def skel_path(k):
        return os.path.join(sd, "s%dc%02d.skel.txt" % (sc, k))

    def mk(k):
        p = skel_path(k)
        if os.path.exists(p):
            return k, open(p, encoding="utf-8-sig").read().strip(), True
        sp, _ = G.prompt_pair(sc, skel, "base")
        seed = 830000 + sc * 1000 + k + a.seed0
        txt = None
        for i in range(5):
            try:
                txt, _ = G._call(sp, seed)
                break
            except SystemExit:
                print("  [retry] skel %s s%dc%02d #%d" % (skel, sc, k, i + 1), flush=True)
                time.sleep(65)
        if txt is None:
            raise RuntimeError("skel 失败 s%dc%02d" % (sc, k))
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
        return k, txt.strip(), False

    skels = {}
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(mk, k) for k in range(1, a.n + 1)]
        for f in as_completed(futs):
            k, s, cached = f.result()
            skels[k] = s
            print("  skel %s s%dc%02d %s（%d 字）" % (skel, sc, k, "已存在" if cached else "ok", len(s)), flush=True)
    print("骨架 %.1f 分钟；填充 %d 篇（句对硬约束）" % ((time.time() - t0) / 60.0, len(skels)), flush=True)

    def one(k):
        name = "s%dc%02d" % (sc, k)
        md = os.path.join(out, name + ".md")
        if os.path.exists(md):
            return (name, G.CJK(open(md, encoding="utf-8-sig").read()), True)
        prompt = PG.build_prompt(sc, skel, "base", skels[k])
        seed = 830000 + sc * 1000 + k + a.seed0 + 17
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
            json.dump({"file": name + ".md", "tag": tag, "skel": skel, "pairglue": True,
                       "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")},
                      fh, ensure_ascii=False, indent=1)
        return (name, G.CJK(txt), False)

    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(one, k) for k in skels]
        for f in as_completed(futs):
            name, cjk, skipped = f.result()
            done += 1
            print("  [%2d/%2d] %-9s %4d 汉字%s" % (done, len(skels), name, cjk,
                                                  "（已存在）" if skipped else ""), flush=True)
    print("完成 %d 份（%.1f 分钟）" % (done, (time.time() - t0) / 60.0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
