# -*- coding: utf-8 -*-
"""SENT 改写（带可选模板补丁）——`plans/841`。

与 `qa_selfcheck3.py` 同引擎，新增：
  --extra    额外的一条约束（中文），插在「只输出改写后的正文」之前
  --suffix   输出目录/文件名后缀，避免覆盖已有一批

用法：
  python -X utf8 code/qa_selfcheck4.py --scene 4 --arm a_s4_len2 --n 20 --target 880 \
         --suffix c3 --extra "不要用重复的词把上一句的结尾接到下一句的开头；每句换个说法。"
"""
from __future__ import annotations

import argparse
import json
import os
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
CENTER = 786

TPL = """下面是一篇小说片段。

%s

现在这个片段有 **%d** 个汉字。请把它%s **%d** 句，每句 **15–25** 个汉字：
- 保持人物、情节、顺序、叙述视角、语体不变；
- 不新增情节，只做句子层面的增删；
%s- 只输出改写后的正文，不要任何说明、不要列句号清单。

【片段】
%s"""


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], (c == 0)
    return n, bool(lg and c3 and ib), bool(WIN[0] <= n <= WIN[1]), bool(c3), bool(ib), round(v, 2)


def make_prompt(text, scene, target, extra):
    n = G.CJK(text)
    k = int(round((target - n) / 20.0))
    if k == 0:
        k = 1 if n < target else -1
    verb = "增加" if k > 0 else "删减"
    line = ("- " + extra.strip() + "\n") if extra and extra.strip() else ""
    return TPL % (G.brief(scene), n, verb, abs(k), line, text)


def run_one(text, scene, idx, target, extra):
    prompt = make_prompt(text, scene, target, extra)
    txt, _ = G._call(prompt, 980000 + scene * 1000 + idx * 7, min_len=200, retries=4)
    return txt.strip()


def summarize(tag, rows, res, extra=False):
    L = [r[0] for r in rows.values()]
    mu, sd = st.mean(L), st.pstdev(L)
    win = sum(1 for x in L if WIN[0] <= x <= WIN[1]) / len(L)
    sw = sum(1 for r in rows.values() if r[1] and r[2]) / len(rows)
    c30 = sum(1 for r in rows.values() if r[3]) / len(rows)
    band = sum(1 for r in rows.values() if r[4]) / len(rows)
    if extra:
        print("%-4s %5d |%7.1f |%6.1f |%6.1f |%7.1f%% |%6.1f%% |%6.1f%% |%6.1f%%" %
              (tag, len(L), mu, sd, abs(mu - CENTER), 100 * win, 100 * sw, 100 * c30, 100 * band))
    res[tag] = dict(n=len(L), mu=round(mu, 1), sd=round(sd, 1), off=round(abs(mu - CENTER), 1),
                    win=round(win, 4), sw=round(sw, 4), c3zero=round(c30, 4), band=round(band, 4))
    return res[tag]


def main() -> int:
    import statistics as _st
    global st
    st = _st
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=4)
    ap.add_argument("--arm", default="a_s4_len2")
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--target", type=int, default=880)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--extra", default="")
    ap.add_argument("--suffix", default="")
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--stop", type=int, default=0)
    a = ap.parse_args()
    out = os.path.join(POOL, "a_s%d_sent%d%s" % (a.scene, a.target, a.suffix))
    os.makedirs(out, exist_ok=True)
    cur = {}
    stop = a.stop if a.stop else (a.start + a.n - 1)
    for i in range(a.start, stop + 1):
        with open(os.path.join(POOL, a.arm, "s%dc%02d.md" % (a.scene, i)), encoding="utf-8-sig") as fh:
            cur[i] = fh.read().strip()
    res = {"scene": a.scene, "arm": a.arm, "n": a.n, "start": a.start, "stop": stop,
           "target": a.target,
           "extra": a.extra, "suffix": a.suffix, "steps": {}}
    print("目标 %d ｜补丁 %s ｜起稿 %s × %d\n" % (a.target, a.suffix or "（无）", a.arm, a.n))
    print("%-4s %5s |%7s |%6s |%6s |%8s |%7s |%7s |%7s" %
          ("轮", "n", "μ", "σ", "偏移", "落窗", "∧", "C3=0", "O3c带"))
    print("-" * 70)
    summarize("R0", {i: gates(t) for i, t in cur.items()}, res["steps"], extra=True)
    done = {}
    todo = {}
    for i, t in cur.items():
        p = os.path.join(out, "s%dc%02d_r1.md" % (a.scene, i))
        if os.path.exists(p) and os.path.getsize(p) > 100:      # 已生成则跳过（429 后续跑）
            with open(p, encoding="utf-8-sig") as fh:
                done[i] = fh.read().strip()
        else:
            todo[i] = t
    if done:
        print("  跳过已生成 %d 篇，本次需生成 %d 篇\n" % (len(done), len(todo)))
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(run_one, todo[i], a.scene, i, a.target, a.extra): i for i in todo}
        for f in as_completed(futs):
            i = futs[f]
            try:
                done[i] = f.result()
            except Exception as e:                 # noqa: BLE001
                print("  !! %d 失败：%s" % (i, e))
                done[i] = cur[i]
    for i, t in done.items():
        open(os.path.join(out, "s%dc%02d_r1.md" % (a.scene, i)), "w", encoding="utf-8").write(t + "\n")
    summarize("R1", {i: gates(t) for i, t in done.items()}, res["steps"], extra=True)
    json.dump(res, open(os.path.join(ROOT, "results", "qa_sentpatch_s%d%s.json" % (a.scene, a.suffix)),
                        "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ results/qa_sentpatch_s%d%s.json" % (a.scene, a.suffix))
    return 0


st = None

if __name__ == "__main__":
    raise SystemExit(main())
