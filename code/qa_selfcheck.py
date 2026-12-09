# -*- coding: utf-8 -*-
"""`plans/815`：**P7' 逐篇自校验重写**。起稿复用已有稿件（0 calls），之后 ≤2 次带字数反馈的改写。

用法：python -X utf8 code/qa_selfcheck.py --scene 4 --arm a_s4_w5 --n 20 --rounds 2
"""
from __future__ import annotations

import argparse
import json
import os
import statistics as st
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import gen_pool_n19 as G           # noqa: E402
from cue_detect import cue_c3      # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
OUT = os.path.join(ROOT, "results", "pool_n19", "a_s4_selfcheck")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)
TARGET, LO, HI = 786, 764, 809

TPL = """下面是一篇小说片段。

%s

现在这个片段有 **%d** 个汉字，但要求正文的汉字数落在 **%d–%d** 之间（目标 %d 字）。

请改写它，使汉字数落在 %d–%d 之间：
- 保持人物、情节、顺序、叙述视角、语体不变；
- 不新增情节、不删情节，只在句子层面增删与调整；
- 只输出改写后的正文，不要任何说明、标题或字数统计。

【片段】
%s"""


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return n, bool(lg and c3 and ib), bool(WIN[0] <= n <= WIN[1]), c3, round(v, 2)


def rewrite(text: str, scene: int, idx: int) -> str:
    n = G.CJK(text)
    prompt = TPL % (G.brief(scene), n, LO, HI, TARGET, LO, HI, text)
    txt, _ = G._call(prompt, 910000 + scene * 1000 + idx + n, min_len=200, retries=4)
    return txt.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=4)
    ap.add_argument("--arm", default="a_s4_w5")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    rows = {}
    starts = {}
    for i in range(1, a.n + 1):
        name = "s%dc%02d" % (a.scene, i)
        p = os.path.join(POOL, a.arm, name + ".md")
        with open(p, encoding="utf-8-sig") as fh:
            starts[i] = fh.read().strip()
    print("起稿：%s × %d 篇（0 calls）\n" % (a.arm, a.n))

    cur = dict(starts)
    rows[0] = {i: gates(t) for i, t in cur.items()}
    for rd in range(1, a.rounds + 1):
        t0 = time.time()
        done = {}
        with ThreadPoolExecutor(max_workers=a.workers) as ex:
            futs = {ex.submit(rewrite, cur[i], a.scene, i): i for i in cur}
            for f in as_completed(futs):
                i = futs[f]
                try:
                    done[i] = f.result()
                except Exception as e:                      # noqa: BLE001
                    print("  !! %d 失败：%s" % (i, e))
                    done[i] = cur[i]
        for i, t in done.items():
            (open(os.path.join(OUT, "s%dc%02d_r%d.md" % (a.scene, i, rd)), "w",
                  encoding="utf-8")).write(t + "\n")
        cur = done
        rows[rd] = {i: gates(t) for i, t in cur.items()}
        print("第 %d 轮改写完成（%.0fs）" % (rd, time.time() - t0))

    print("\n%-4s %6s ｜%7s ｜%6s ｜%8s ｜%7s ｜%7s ｜%7s" %
          ("轮", "n", "μ", "σ", "落窗", "∧", "严格", "C3=0"))
    res = {"scene": a.scene, "arm": a.arm, "n": a.n, "rounds": a.rounds, "steps": {}}
    for rd in sorted(rows):
        L = [rows[rd][i][0] for i in rows[rd]]
        mu, sd = st.mean(L), st.pstdev(L)
        win = sum(1 for x in L if LO <= x <= HI) / len(L)
        sw = sum(1 for i in rows[rd] if rows[rd][i][1] and rows[rd][i][2]) / len(rows[rd])
        stg = sum(1 for i in rows[rd] if rows[rd][i][1]) / len(rows[rd])
        c30 = sum(1 for i in rows[rd] if rows[rd][i][3]) / len(rows[rd])
        print("R%-3d %6d ｜%7.1f ｜%6.1f ｜%7.1f%% ｜%6.1f%% ｜%6.1f%% ｜%6.1f%%" %
              (rd, len(L), mu, sd, 100 * win, 100 * sw, 100 * stg, 100 * c30))
        res["steps"]["R%d" % rd] = dict(mu=round(mu, 1), sd=round(sd, 1), win=round(win, 4),
                                        sw=round(sw, 4), strict=round(stg, 4), c3zero=round(c30, 4))

    d = [1.0 if rows[a.rounds][i][2] else 0.0 for i in rows[0]] if a.rounds else []
    d0 = [1.0 if rows[0][i][2] else 0.0 for i in rows[0]]
    diffs = [x - y for x, y in zip(d, d0)]
    sd_d = st.pstdev(diffs) if len(diffs) > 1 else 0.0
    mde = 2.8 * sd_d / (len(diffs) ** 0.5) if sd_d else 0.0
    print("\n配对：落窗 %.1f%% → %.1f%%（**%+.1fpp**）；逐篇差 σ=%.3f ⇒ **配对 MDE = %.1fpp**（n=%d）"
          % (100 * st.mean(d0), 100 * st.mean(d), 100 * (st.mean(d) - st.mean(d0)), sd_d,
             100 * mde, len(diffs)))
    res["paired"] = dict(win0=round(st.mean(d0), 4), winN=round(st.mean(d), 4),
                         delta=round(st.mean(d) - st.mean(d0), 4), sd_diff=round(sd_d, 4),
                         mde=round(mde, 4))
    json.dump(res, open(os.path.join(ROOT, "results", "qa_selfcheck_s%d.json" % a.scene),
                        "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ results/qa_selfcheck_s%d.json" % a.scene)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
