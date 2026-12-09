# -*- coding: utf-8 -*-
"""`plans/742`：**句对硬约束 + 生成时长度约束**（两门同时加压）。

动机（`A317`）：配方的瓶颈已从咬合转到长度；`plans/255`（P7）证明「不少于二十六句」
能把长度门 19.2%→39.2%（+20pp 超 MDE）**但 `O3c` 掉 9.55（超 MDE）**。
⇒ 本脚本把「长度」与「句对承接」**同时**写进 fill，测能否「抬长度门而不塌咬合」。

用法：python -X utf8 code/qa_skel_pglen.py --skel chain --scene 3 --n 10 --tag a_x3pgL
"""
import argparse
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

# 句对硬约束（与 qa_gen_pairglue.EXTRA 同义）+ 长度双边约束（600–900，写作 700–860 留余量）
BOTH = (
    "【字数硬约束】\n"
    "全文汉字数必须落在 **七百到八百六十之间**：写完先自己数一遍，"
    "不足七百就补一两个具体的动作或物件描写，超过八百六十就删掉重复的解释；"
    "**不要**用对话行凑字数。\n"
    "\n"
    "【句对硬约束】\n"
    "每一对相邻句都必须咬合：下一句必须**至少出现一个**上一句里的具体名词"
    "（人、物件、地名、数字都算），可以是同一个词，也可以是明确的指代；"
    "不允许连续两句各说各的。\n"
    "\n"
    "场景："
)


def build_prompt(sc: int, skel: str, skeleton: str) -> str:
    _, fp = G.prompt_pair(sc, skel, "base")
    assert "场景：" in fp, "prompt 里没找到场景行"
    fp = fp.replace("场景：", BOTH, 1)
    return fp.replace("@@BEATS@@", skeleton)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skel", default="chain")
    ap.add_argument("--scene", type=int, default=3)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--tag", default="a_x3pgL")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed0", type=int, default=11600)
    a = ap.parse_args()
    sc, skel = a.scene, a.skel
    sd = os.path.join(ROOT, "results", "pool_n19", "_qa_skel_len")
    out = os.path.join(ROOT, "results", "pool_n19", a.tag)
    os.makedirs(out, exist_ok=True)
    skels, missing = {}, []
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
    print("骨架齐（%d 个）；填充 长度+句对 双约束 %d 篇" % (len(skels), len(skels)), flush=True)
    t0 = time.time()

    def one(k):
        name = "s%dc%02d" % (sc, k)
        md = os.path.join(out, name + ".md")
        if os.path.exists(md):
            return (name, G.CJK(open(md, encoding="utf-8-sig").read()), True)
        prompt = build_prompt(sc, skel, skels[k])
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
        return (name, G.CJK(txt), False)

    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for f in as_completed([ex.submit(one, k) for k in sorted(skels)]):
            name, n, cached = f.result()
            done += 1
            print("  [%2d/%d] %s %5d 汉字%s" % (done, len(skels), name, n, "（已存在）" if cached else ""), flush=True)
    print("完成 %d 份（%.1f 分钟）" % (done, (time.time() - t0) / 60.0), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
