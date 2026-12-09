# -*- coding: utf-8 -*-
"""`plans/895`：**同场景换题**（外部效度缺口 `A170`）——用自造的新题面生成新素材，再跑 v7 管道。

每篇 2 calls（七拍骨架 + 正文）。题面在 PREMISES 里写死，**生成前不得修改**。

用法：
  python -X utf8 code/qa_matvar.py --premise 1 --n 30 --tag a_mat2_p1 --target 950 \
         --extra "禁止使用下列词：忽然、微微、轻轻、仿佛、空气。"
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G  # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")

# 场景 2 的题面变体（**心理/情绪场景**，与原题同一类型、不同人事）
PREMISES = {
    1: """场景：深夜的旧书店里，一个中年女人在卖掉亡夫留下的藏书。她想留下其中一本，却在
最后一刻把它放进了收购的纸箱。收书人一句多余的话都没说。""",
    2: """场景：搬家那天，一个年轻男人回到空了的出租屋取落下的东西。屋里只剩墙上的一排
钉子眼和窗台上的一盆没人要的绿萝。他蹲下来擦了很久的灰。""",
    3: """场景：医院的走廊长椅上，一个女孩陪着刚做完检查的母亲等结果。母亲睡着了，女孩
手里捏着一张写着号码的纸，反复把它对折又展开。护士叫号叫到别人的名字。""",
}

SKEL = """把下面这段小说要写的情节，拆成 7 个 beat（事件拍）。每个 beat 一行，只写「谁做什么、结果怎样」，
不要写成正文，不要描写，不要对话。
输出格式：一行一个 beat，行首编号 1. 2. 3. …

场景：%s"""

HEAD = """下面是一段中文小说片段的写作任务，以及已经定好的七个 beat。请照着这七个 beat 写成正文。

把每个 beat 写成 2 到 3 句，七个 beat 按顺序推进，不要跳过、不要合并、不要加新的 beat。

【衔接要求（最重要）】
- 每个 beat 里要出现上一行「复用」那件实物的**另一个说法**：上一行写「书」，这里写「那本旧册子」「册页」。
  **接着写，不重复写**：同一个词不要原样连写两遍。
- 每五六句里有一句用承接词开头就够：于是、所以、但是、然后、后来、因此、不过。
- 人、物在连续几句里是同一个对象时，用「他／她／它／这／那」接着写；但第一次提到它要先写出名字。
%s
【形式要求】
- 全文约 1200 汉字，一次成稿。
- 25 到 30 句；六字以内的短句不超过 5 句，四十字以上的长句 5 到 6 句，其余中长句。
- 分 9 到 11 个自然段，每段 100 到 220 字，每段至少三句；段之间空一行，段首不缩进。
- 引号里的对话约占 12%% 到 18%%。
- 每段最后一句不超过八字，且必须是一个动作或一句对话。
- 要写环境，就让人物先有个动作，环境从那动作里带出来，一句就够。

场景：%s

=== 七个 beat ===
@@BEATS@@

现在开始写正文，只输出正文。"""


def one(premise: str, k: int, target: int, extra: str) -> str:
    sp = SKEL % premise
    fp = HEAD % ("- " + extra.strip() + "\n" if extra.strip() else "", premise)
    seed = 910000 + k * 13
    beats, _ = G._call(sp, seed, min_len=60, retries=4)
    txt, _ = G._call(fp.replace("@@BEATS@@", beats), seed + 7, min_len=200, retries=4)
    return txt.strip()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--premise", type=int, required=True, choices=[1, 2, 3])
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--target", type=int, default=950)
    ap.add_argument("--extra", default="")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()

    out = os.path.join(POOL, a.tag)
    os.makedirs(out, exist_ok=True)
    prem = PREMISES[a.premise]
    (open(os.path.join(out, "_premise.md"), "w", encoding="utf-8")).write(prem + "\n")

    def work(k):
        f = os.path.join(out, "m%02d.md" % k)
        if os.path.exists(f) and os.path.getsize(f) > 200:
            return k, "skip"
        t = one(prem, k, a.target, a.extra)
        open(f, "w", encoding="utf-8").write(t + "\n")
        return k, G.CJK(t)

    ok = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(work, k): k for k in range(1, a.n + 1)}
        for fu in as_completed(futs):
            k, v = fu.result()
            ok += 1
            print("  %02d %s  完成 %d/%d" % (k, v, ok, a.n), flush=True)
    lens = []
    for k in range(1, a.n + 1):
        f = os.path.join(out, "m%02d.md" % k)
        if os.path.exists(f):
            lens.append(G.CJK(open(f, encoding="utf-8-sig").read()))
    print("→ %s  n=%d 汉字 μ=%.1f" % (out, len(lens), sum(lens) / max(1, len(lens))))


if __name__ == "__main__":
    main()
