# -*- coding: utf-8 -*-
"""`plans/686`：**给骨架加压**——要求"同一件实物至少在三个 beat 里出现"，看正文咬合（`O3c`）能否上去。

骨架提示词改写（内存里追加，不改 `gen_pool_n19.py`）；填充提示词与 `a_lenctl` 完全一致。
用法：python -X utf8 code/qa_gen_dense.py --n 30 --scenes 1 --workers 4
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

ADD = """
另外三条硬性要求（写 beat 时就要做到）：
1. 每个 beat 都要写出它复用的那件实物的名字；
2. 同一件实物要在**至少三个 beat** 里出现（可以用不同叫法）；
3. 不要写正文、不要描写，只写七行 beat。
"""
TAG = "a_dense_skel"


def dense_skel_prompt(sc: int, skel: str, fill: str) -> str:
    sp, _ = G.prompt_pair(sc, skel, fill)
    return sp.rstrip() + "\n" + ADD


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--scenes", default="1")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--skel", default="chain")
    ap.add_argument("--fill", default="base")
    ap.add_argument("--seed0", type=int, default=9700)
    a = ap.parse_args()
    scenes = [int(x) for x in a.scenes.split(",") if x.strip()]
    out = os.path.join(ROOT, "results", "pool_n19", TAG)
    os.makedirs(out, exist_ok=True)
    jobs = [(sc, k) for sc in scenes for k in range(1, a.n + 1)]
    print("[%s] 待生成 %d 份（骨架加压 + 原填充），并发 %d" % (TAG, len(jobs), a.workers), flush=True)
    t0 = time.time()

    def one(sc, k):
        name = "s%dc%02d" % (sc, k)
        md = os.path.join(out, name + ".md")
        if os.path.exists(md):
            return dict(file=name, n_cjk=G.CJK(open(md, encoding="utf-8-sig").read()), skipped=True)
        sp = dense_skel_prompt(sc, a.skel, a.fill)
        _, fp = G.prompt_pair(sc, a.skel, a.fill)
        seed = 830000 + sc * 1000 + k + a.seed0
        sk_txt = None
        for i in range(5):
            try:
                sk_txt, _ = G._call(sp, seed)
                break
            except SystemExit:
                print("  [retry] skel %s #%d" % (name, i + 1), flush=True)
                time.sleep(65)
        if sk_txt is None:
            raise RuntimeError("骨架失败 %s" % name)
        with open(os.path.join(out, name + ".skel.txt"), "w", encoding="utf-8") as fh:
            fh.write(sk_txt + "\n")
        txt = None
        for i in range(5):
            try:
                txt, _ = G._call(fp.replace("@@BEATS@@", sk_txt), seed + 7)
                break
            except SystemExit:
                print("  [retry] fill %s #%d" % (name, i + 1), flush=True)
                time.sleep(65)
        if txt is None:
            raise RuntimeError("填充失败 %s" % name)
        with open(md, "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
        meta = {"file": name + ".md", "tag": TAG, "skel": a.skel + "+dense", "fill": a.fill,
                "n_cjk": G.CJK(txt), "skel_cjk": G.CJK(sk_txt),
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")}
        with open(md + ".meta.json", "w", encoding="utf-8") as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=1)
        return meta

    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one, sc, k): (sc, k) for sc, k in jobs}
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
