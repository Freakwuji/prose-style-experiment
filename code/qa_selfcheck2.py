# -*- coding: utf-8 -*-
"""`plans/817`：P7'' 两条救法 A/B（超射 900 字 vs 句子数改写），同一批起稿、各 1 轮。≤40 calls。

用法：python -X utf8 code/qa_selfcheck2.py --scene 4 --arm a_s4_w5 --n 20 --mode both
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics as st
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import gen_pool_n19 as G           # noqa: E402
from cue_detect import cue_c3      # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
OUT = os.path.join(ROOT, "results", "pool_n19", "a_s4_rescue")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)
TARGET, LO, HI = 786, 764, 809
OVER = 900

TPL_OVER = """下面是一篇小说片段。

%s

请改写它，使汉字数达到 **%d** 字左右（现在偏少）：
- 保持人物、情节、顺序、叙述视角、语体不变；
- 不新增情节，只在句子层面扩写与调整；
- 只输出改写后的正文，不要任何说明。

【片段】
%s"""

TPL_SENT = """下面是一篇小说片段。

%s

现在这个片段有 **%d** 个汉字。请把它%s **%d** 句，每句 **15–25** 个汉字：
- 保持人物、情节、顺序、叙述视角、语体不变；
- 不新增情节，只做句子层面的增删；
- 只输出改写后的正文，不要任何说明、不要列句号清单。

【片段】
%s"""


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return n, bool(lg and c3 and ib), bool(WIN[0] <= n <= WIN[1]), c3, round(v, 2)


def make_prompt(mode, text, scene):
    n = G.CJK(text)
    if mode == "over":
        return TPL_OVER % (G.brief(scene), OVER, text)
    k = int(round((TARGET - n) / 20.0))
    if k > 0:
        return TPL_SENT % (G.brief(scene), n, "增加", k, text)
    return TPL_SENT % (G.brief(scene), n, "删减", abs(k), text)


def run_one(mode, text, scene, idx):
    prompt = make_prompt(mode, text, scene)
    txt, _ = G._call(prompt, 950000 + scene * 1000 + idx + len(prompt) % 97, min_len=200, retries=4)
    return txt.strip()


def summarize(tag, rows, res):
    L = [rows[i][0] for i in rows]
    mu, sd = st.mean(L), st.pstdev(L)
    win = sum(1 for x in L if LO <= x <= HI) / len(L)
    sw = sum(1 for i in rows if rows[i][1] and rows[i][2]) / len(rows)
    stg = sum(1 for i in rows if rows[i][1]) / len(rows)
    c30 = sum(1 for i in rows if rows[i][3]) / len(rows)
    print("%-8s %5d ｜%7.1f ｜%6.1f ｜%7.1f ｜%7.1f%% ｜%6.1f%% ｜%6.1f%% ｜%6.1f%%" %
          (tag, len(L), mu, sd, abs(mu - TARGET), 100 * win, 100 * sw, 100 * stg, 100 * c30))
    res[tag] = dict(n=len(L), mu=round(mu, 1), sd=round(sd, 1), off=round(abs(mu - TARGET), 1),
                    win=round(win, 4), sw=round(sw, 4), strict=round(stg, 4), c3zero=round(c30, 4))
    return res[tag]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=4)
    ap.add_argument("--arm", default="a_s4_w5")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--mode", default="both")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    modes = ["over", "sent"] if a.mode == "both" else [a.mode]

    starts = {}
    for i in range(1, a.n + 1):
        p = os.path.join(POOL, a.arm, "s%dc%02d.md" % (a.scene, i))
        with open(p, encoding="utf-8-sig") as fh:
            starts[i] = fh.read().strip()

    res = {"scene": a.scene, "arm": a.arm, "n": a.n, "arms": {}}
    print("%-8s %5s ｜%7s ｜%6s ｜%7s ｜%8s ｜%7s ｜%7s ｜%7s" %
          ("臂", "n", "μ", "σ", "|μ−786|", "落窗", "∧", "严格", "C3=0"))
    print("-" * 78)
    summarize("R0", {i: gates(t) for i, t in starts.items()}, res["arms"])

    for mode in modes:
        done = {}
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            futs = {ex.submit(run_one, mode, starts[i], a.scene, i): i for i in starts}
            for f in as_completed(futs):
                i = futs[f]
                try:
                    done[i] = f.result()
                except Exception as e:                 # noqa: BLE001
                    print("  !! %s %d 失败：%s" % (mode, i, e))
                    done[i] = starts[i]
        for i, t in done.items():
            open(os.path.join(OUT, "s%dc%02d_%s.md" % (a.scene, i, mode)), "w",
                 encoding="utf-8").write(t + "\n")
        summarize(mode.upper(), {i: gates(t) for i, t in done.items()}, res["arms"])

    base = res["arms"]["R0"]["win"]
    for mode in modes:
        key = mode.upper()
        delta = res["arms"][key]["win"] - base
        sd_d = 0.25
        res["arms"][key]["delta_win"] = round(delta, 4)
        res["arms"][key]["mde"] = round(2.8 * sd_d / math.sqrt(a.n), 4)
        print("⇒ %s：落窗 %+.1fpp（保守 MDE≈%.1fpp）｜|μ−786| %s（R0 %.1f / 直接要 786 得 89.5）"
              % (key, 100 * delta, 100 * res["arms"][key]["mde"], res["arms"][key]["off"],
                 res["arms"]["R0"]["off"]))
    json.dump(res, open(os.path.join(ROOT, "results", "qa_selfcheck_rescue_s%d.json" % a.scene),
                        "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ results/qa_selfcheck_rescue_s%d.json" % a.scene)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
