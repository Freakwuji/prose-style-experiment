# -*- coding: utf-8 -*-
"""`plans/706`：**短稿兜底 = 重采样**——只对越出长度门的稿子按同骨架再生成一次。

用法：python -X utf8 code/qa_resample.py --src a_pairglue_lo --dst a_pairglue_lo_rs --workers 4
"""
import argparse
import json
import os
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402
import qa_gen_len as GL           # noqa: E402
import qa_gen_pairglue_lo as PL   # noqa: E402

LO, HI = 600, 900


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="a_pairglue_lo")
    ap.add_argument("--dst", default="a_pairglue_lo_rs")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed0", type=int, default=10500)
    a = ap.parse_args()
    sdir = os.path.join(ROOT, "results", "pool_n19", a.src)
    ddir = os.path.join(ROOT, "results", "pool_n19", a.dst)
    os.makedirs(ddir, exist_ok=True)
    files = sorted(f for f in os.listdir(sdir) if re.match(r"s.*c.*\.md$", f))
    # 先全量复制（含 meta）
    for f in files:
        shutil.copy2(os.path.join(sdir, f), os.path.join(ddir, f))
    todo = []
    for f in files:
        t = open(os.path.join(sdir, f), encoding="utf-8-sig").read().strip()
        n = G.CJK(t)
        if not (LO <= n <= HI):
            todo.append((f, n))
    print("[%s] 基底 %s：%d 篇，越界 %d 篇（<600 %d / >900 %d）→ 各重抽 1 次"
          % (a.dst, a.src, len(files), len(todo),
             sum(1 for _, n in todo if n < LO), sum(1 for _, n in todo if n > HI)), flush=True)
    t0 = time.time()

    def one(fname, n_old):
        k = int(re.search(r"c(\d+)", fname).group(1))
        sc = int(re.search(r"s(\d+)", fname).group(1))
        sp = GL._skel_path(sc, k)
        skel = open(sp, encoding="utf-8-sig").read().strip()
        fp = PL.build_prompt(sc, "chain", "base", skel)
        seed = 830000 + sc * 1000 + k + a.seed0
        txt = None
        for i in range(5):
            try:
                txt, _ = G._call(fp, seed)
                break
            except SystemExit:
                print("  [retry] %s #%d" % (fname, i + 1), flush=True)
                time.sleep(65)
        if txt is None:
            raise RuntimeError("重抽失败 %s" % fname)
        n_new = G.CJK(txt)
        ok = LO <= n_new <= HI
        if ok:
            with open(os.path.join(ddir, fname), "w", encoding="utf-8") as fh:
                fh.write(txt + "\n")
            meta = {"file": fname, "tag": a.dst, "resampled": True,
                    "n_cjk_old": n_old, "n_cjk": n_new,
                    "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+0800")}
            with open(os.path.join(ddir, fname + ".meta.json"), "w", encoding="utf-8") as fh:
                json.dump(meta, fh, ensure_ascii=False, indent=1)
        return dict(file=fname, n_old=n_old, n_new=n_new, kept=ok)

    ok_n = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(one, f, n): f for f, n in todo}
        for fu in as_completed(futs):
            try:
                m = fu.result()
            except Exception as e:                  # noqa: BLE001
                print("[ERR] %s %s: %s" % (futs[fu], type(e).__name__, e), flush=True)
                continue
            ok_n += 1 if m["kept"] else 0
            print("  %-10s %4d → %4d %s" % (m["file"], m["n_old"], m["n_new"],
                                            "换" if m["kept"] else "留原稿"), flush=True)
    print("重采样成功 %d / %d（%.1f 分钟）" % (ok_n, len(todo), (time.time() - t0) / 60.0))
    sys.path.insert(0, os.path.join(ROOT, "code"))
    from qa_truthguard import save_json                    # A617 写前守卫：这个文件名不带参数 tag，
    save_json(os.path.join(ROOT, "results", "qa_resample.json"),
              {"src": a.src, "dst": a.dst, "todo": len(todo), "ok": ok_n})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
