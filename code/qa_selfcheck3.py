# -*- coding: utf-8 -*-
"""`plans/819`：**P7''' 句子数改写两步改进**——目标校准 761 + 第二轮压 σ。≤40 calls。

用法：python -X utf8 code/qa_selfcheck3.py --scene 4 --arm a_s4_w5 --n 20 --target 761 --rounds 2
"""
from __future__ import annotations

import argparse
import json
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
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)
CENTER, LO, HI = 786, 764, 809

TPL = """下面是一篇小说片段。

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


def make_prompt(text, scene, target):
    n = G.CJK(text)
    k = int(round((target - n) / 20.0))
    if k == 0:
        k = 1 if n < target else -1
    verb = "增加" if k > 0 else "删减"
    return TPL % (G.brief(scene), n, verb, abs(k), text)


def run_one(text, scene, idx, rnd, target):
    prompt = make_prompt(text, scene, target)
    txt, _ = G._call(prompt, 970000 + scene * 1000 + idx * 7 + rnd, min_len=200, retries=4)
    return txt.strip()


def summarize(tag, rows, res):
    L = [rows[i][0] for i in rows]
    mu, sd = st.mean(L), st.pstdev(L)
    win = sum(1 for x in L if LO <= x <= HI) / len(L)
    sw = sum(1 for i in rows if rows[i][1] and rows[i][2]) / len(rows)
    stg = sum(1 for i in rows if rows[i][1]) / len(rows)
    c30 = sum(1 for i in rows if rows[i][3]) / len(rows)
    print("%-4s %5d ｜%7.1f ｜%6.1f ｜%7.1f ｜%7.1f%% ｜%6.1f%% ｜%6.1f%% ｜%6.1f%%" %
          (tag, len(L), mu, sd, abs(mu - CENTER), 100 * win, 100 * sw, 100 * stg, 100 * c30))
    res[tag] = dict(n=len(L), mu=round(mu, 1), sd=round(sd, 1), off=round(abs(mu - CENTER), 1),
                    win=round(win, 4), sw=round(sw, 4), strict=round(stg, 4), c3zero=round(c30, 4))
    return res[tag]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=4)
    ap.add_argument("--arm", default="a_s4_w5")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--target", type=int, default=761)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    out = os.path.join(POOL, "a_s4_sent%d" % a.target)
    os.makedirs(out, exist_ok=True)

    cur = {}
    for i in range(1, a.n + 1):
        with open(os.path.join(POOL, a.arm, "s%dc%02d.md" % (a.scene, i)), encoding="utf-8-sig") as fh:
            cur[i] = fh.read().strip()

    res = {"scene": a.scene, "arm": a.arm, "n": a.n, "target": a.target, "rounds": a.rounds, "steps": {}}
    print("目标 %d ｜起稿 %s × %d（0 calls）\n" % (a.target, a.arm, a.n))
    print("%-4s %5s ｜%7s ｜%6s ｜%7s ｜%8s ｜%7s ｜%7s ｜%7s" %
          ("轮", "n", "μ", "σ", "|μ−786|", "落窗", "∧", "严格", "C3=0"))
    print("-" * 78)
    res["steps"]["R0"] = summarize("R0", {i: gates(t) for i, t in cur.items()}, res["steps"])
    for rd in range(1, a.rounds + 1):
        done = {}
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            futs = {ex.submit(run_one, cur[i], a.scene, i, rd, a.target): i for i in cur}
            for f in as_completed(futs):
                i = futs[f]
                try:
                    done[i] = f.result()
                except Exception as e:                 # noqa: BLE001
                    print("  !! 第%d轮 %d 失败：%s" % (rd, i, e))
                    done[i] = cur[i]
        for i, t in done.items():
            open(os.path.join(out, "s%dc%02d_r%d.md" % (a.scene, i, rd)), "w",
                 encoding="utf-8").write(t + "\n")
        cur = done
        res["steps"]["R%d" % rd] = summarize("R%d" % rd, {i: gates(t) for i, t in cur.items()},
                                             res["steps"])

    fin = res["steps"]["R%d" % a.rounds]
    base = res["steps"]["R0"]["win"]
    sd_d = st.pstdev([(1.0 if gates(t)[2] else 0.0) for t in cur.values()] +
                     [-(1.0 if x else 0.0) for x in [gates(t)[2] for t in
                                                     [open(os.path.join(POOL, a.arm,
                                                                        "s%dc%02d.md" % (a.scene, i)),
                                                           encoding="utf-8-sig").read().strip()
                                                      for i in range(1, a.n + 1)]]])
    print("\n⇒ 落窗 %.1f%% → %.1f%%（**%+.1fpp**）｜σ 90.3 → %.1f｜|μ−786| 25.0 → %.1f"
          % (100 * base, 100 * fin["win"], 100 * (fin["win"] - base), fin["sd"], fin["off"]))
    res["delta_win"] = round(fin["win"] - base, 4)
    json.dump(res, open(os.path.join(ROOT, "results", "qa_selfcheck_sent%d_s%d.json" % (a.target, a.scene)),
                        "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ results/qa_selfcheck_sent%d_s%d.json" % (a.target, a.scene))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
