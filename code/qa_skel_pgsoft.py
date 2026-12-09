# -*- coding: utf-8 -*-
"""`plans/726`：**软版**句对约束（剂量 ½）——「尽量」而非「必须」。

用法：python -X utf8 code/qa_skel_pgsoft.py --skel chain --scene 3 --n 10 --tag a_x3pgsoft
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

SOFT = (
    "【句对承接（柔性）】\n"
    "写完一句之后，下一句**尽量**把上一句里出现过的某个具体东西再点一次名（物件、地名、数字都算）；\n"
    "能自然做到就做，做不到就用自然的方式过渡，不要为了点名字而扭曲句子。\n"
    "\n"
    "场景："
)


def build_soft_prompt(sc: int, skel: str, fill: str, skeleton: str) -> str:
    _, fp = G.prompt_pair(sc, skel, fill)
    assert "场景：" in fp, "prompt 里没找到场景行"
    fp = fp.replace("场景：", SOFT, 1)
    return fp.replace("@@BEATS@@", skeleton)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skel", default="chain")
    ap.add_argument("--scene", type=int, default=3)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--tag", default="a_x3pgsoft")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed0", type=int, default=11500)
    a = ap.parse_args()
    sc, skel = a.scene, a.skel
    sd = os.path.join(ROOT, "results", "pool_n19", "_qa_skel_len")
    out = os.path.join(ROOT, "results", "pool_n19", a.tag)
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    skels = {}
    missing = []
    for k in range(1, a.n + 1):
        p = os.path.join(sd, "s%dc%02d.skel.txt" % (sc, k))
        if os.path.exists(p):
            skels[k] = open(p, encoding="utf-8-sig").read().strip()
        else:
            missing.append(k)
    if missing:
        print("补 %d 个骨架：%s" % (len(missing), missing), flush=True)
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            futs = {ex.submit(GL.make_skeleton, sc, k, skel, "base", a.seed0): k
                    for k in missing}
            for f in as_completed(futs):
                k = futs[f]
                skels[k] = f.result()
                print("  skel s%dc%02d ok（%d 字）" % (sc, k, len(skels[k])), flush=True)
    print("骨架齐（%d 个）；填充软版 %d 篇" % (len(skels), len(skels)), flush=True)

    def one(k):
        name = "s%dc%02d" % (sc, k)
        md = os.path.join(out, name + ".md")
        if os.path.exists(md):
            return (name, G.CJK(open(md, encoding="utf-8-sig").read()), True)
        prompt = build_soft_prompt(sc, skel, "base", skels[k])
        seed = 830000 + sc * 1000 + k + a.seed0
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
            json.dump({"file": name + ".md", "tag": a.tag, "skel": skel, "scene": sc,
                       "pairglue": "soft",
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
