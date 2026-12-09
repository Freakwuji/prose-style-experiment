# -*- coding: utf-8 -*-
"""`plans/676`：**生成侧长度指令**试验——只把「全文约 1200 汉字」改成「约 780 汉字」，看篇幅是否落进人类窗。

两臂同批：`a_lenctl`（原样）/ `a_len780`（改那一行）。骨架每篇生成一次、两臂共用。
不改 `code/gen_pool_n19.py`（只读导入，内存里替换 prompt 字符串）。

用法：python -X utf8 code/qa_gen_len.py --n 30 --scenes 1 --workers 4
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

import gen_pool_n19 as G   # noqa: E402  只读复用

OLD = "全文约 1200 汉字"
NEW = "全文约 780 汉字"
SKEL_DIR = os.path.join(ROOT, "results", "pool_n19", "_qa_skel_len")


def _skel_path(sc: int, k: int) -> str:
    return os.path.join(SKEL_DIR, "s%dc%02d.skel.txt" % (sc, k))


def make_skeleton(sc: int, k: int, skel: str, fill: str, seed0: int) -> str:
    p = _skel_path(sc, k)
    if os.path.exists(p):
        return open(p, encoding="utf-8-sig").read().strip()
    sp, _ = G.prompt_pair(sc, skel, fill)
    seed = 830000 + sc * 1000 + k + seed0
    txt = None
    for attempt in range(5):
        try:
            txt, _ = G._call(sp, seed)
            break
        except SystemExit:
            print("  [retry] skel s%dc%02d 第 %d 次" % (sc, k, attempt + 1), flush=True)
            time.sleep(65)
    if txt is None:
        raise RuntimeError("skel 生成失败 s%dc%02d" % (sc, k))
    os.makedirs(SKEL_DIR, exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(txt + "\n")
    return txt


def make_draft(tag: str, sc: int, k: int, skeleton: str, skel: str, fill: str,
               change: bool, seed0: int) -> dict:
    out = os.path.join(ROOT, "results", "pool_n19", tag)
    os.makedirs(out, exist_ok=True)
    name = "s%dc%02d" % (sc, k)
    md = os.path.join(out, name + ".md")
    if os.path.exists(md):
        return dict(file=name, tag=tag, n_cjk=G.CJK(open(md, encoding="utf-8-sig").read()), skipped=True)
    _, fp = G.prompt_pair(sc, skel, fill)
    if change:
        assert OLD in fp, "prompt 里没找到目标行"
        fp = fp.replace(OLD, NEW)
    seed = 830000 + sc * 1000 + k + seed0 + 7
    txt = None
    for attempt in range(5):
        try:
            txt, _ = G._call(fp.replace("@@BEATS@@", skeleton), seed)
            break
        except SystemExit:
            print("  [retry] %s 第 %d 次" % (name, attempt + 1), flush=True)
            time.sleep(65)
    if txt is None:
        raise RuntimeError("生成失败 %s/%s" % (tag, name))
    with open(md, "w", encoding="utf-8") as fh:
        fh.write(txt + "\n")
    meta = {"file": name + ".md", "tag": tag, "skel": skel, "fill": fill,
            "len_instr": NEW if change else OLD, "n_cjk": G.CJK(txt),
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")}
    with open(md + ".meta.json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    return meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--scenes", default="1")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--skel", default="chain")
    ap.add_argument("--fill", default="base")
    ap.add_argument("--seed0", type=int, default=9000)
    a = ap.parse_args()
    scenes = [int(x) for x in a.scenes.split(",") if x.strip()]
    t0 = time.time()
    print("骨架：%d 篇（两臂共用）" % (len(scenes) * a.n), flush=True)
    skels = {}
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(make_skeleton, sc, k, a.skel, a.fill, a.seed0): (sc, k)
                for sc in scenes for k in range(1, a.n + 1)}
        for f in as_completed(futs):
            sc, k = futs[f]
            skels[(sc, k)] = f.result()
            print("  skel s%dc%02d ok（%d 字）" % (sc, k, len(skels[(sc, k)])), flush=True)
    print("骨架完成 %.1f 分钟；开始填充 2×%d 篇" % ((time.time() - t0) / 60.0, len(skels)), flush=True)
    jobs = []
    for tag, change in (("a_lenctl", False), ("a_len780", True)):
        for (sc, k), sk in skels.items():
            jobs.append((tag, sc, k, sk, change))
    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(make_draft, tag, sc, k, sk, a.skel, a.fill, change, a.seed0):
                (tag, sc, k) for tag, sc, k, sk, change in jobs}
        for f in as_completed(futs):
            tag, sc, k = futs[f]
            try:
                m = f.result()
            except Exception as e:                  # noqa: BLE001
                print("[ERR] %s s%dc%02d %s: %s" % (tag, sc, k, type(e).__name__, e), flush=True)
                continue
            done += 1
            print("  [%2d/%2d] %-12s %-8s %4d 汉字" % (done, len(jobs), tag, m["file"], m["n_cjk"]), flush=True)
    print("完成 %d 份（%.1f 分钟）" % (done, (time.time() - t0) / 60.0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
