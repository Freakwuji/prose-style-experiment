# -*- coding: utf-8 -*-
"""`plans/807`：**重复随机切分交叉验证**（R=200，训练/测试各 60）。

预先把所有臂 × 120 篇的三门结果算成矩阵，之后每次切分只是矩阵取值 ⇒ 200 次很快。
报：(a) 200 次测试侧均值；(b) 逐篇平均 + 95% bootstrap CI（n=120）；(c) MDE（n=120 vs 人类 300）。

**0 calls**。

用法：python -X utf8 code/qa_cv_rep.py --scene 1 --kmax 10 --rep 200
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS          # noqa: E402
import gen_pool_n19 as G           # noqa: E402
from cue_detect import cue_c3      # noqa: E402

POOL = os.path.join(ROOT, "results", "pool_n19")
WIN, GATE, BAND = (764, 809), (600, 900), (39.13, 78.26)
SKIP = re.compile(r"_c3$|_rs$|_rs_c3$|k\d+$|kB$|^a_human|_rew$")
HUMAN_WIN = 0.513


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return n, bool(lg and c3 and ib), bool(WIN[0] <= n <= WIN[1])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--kmax", type=int, default=10)
    ap.add_argument("--rep", type=int, default=200)
    ap.add_argument("--target", type=int, default=786)
    ap.add_argument("--boot", type=int, default=1000)
    a = ap.parse_args()
    pref = "s%dc" % a.scene
    prov = {x["tag"]: x for x in json.load(
        open(os.path.join(ROOT, "results", "qa_provenance_s%d.json" % a.scene),
             encoding="utf-8"))["rows"]}
    block = ["%s%s" % (pref, str(i).zfill(2)) for i in range(1, 121)]

    arms = {}
    for tag in sorted(os.listdir(POOL)):
        d = os.path.join(POOL, tag)
        if not tag.startswith("a_") or not os.path.isdir(d) or SKIP.search(tag):
            continue
        if not all(os.path.exists(os.path.join(d, i + ".md")) for i in block):
            continue
        rows = []
        for i in block:
            with open(os.path.join(d, i + ".md"), encoding="utf-8-sig") as fh:
                rows.append(gates(fh.read().strip()))
        arms[tag] = rows
    par = {t: t for t in arms}

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    for t in arms:
        p = prov.get(t)
        if p and p.get("src") in arms and p.get("src_frac", 0) >= 0.8:
            x, y = find(t), find(p["src"])
            if x != y:
                par[x] = y
    cl = {}
    for t in arms:
        cl.setdefault(find(t), []).append(t)

    def mu(t):
        return st.mean([r[0] for r in arms[t]])

    cand = sorted(min(c, key=lambda t: abs(mu(t) - a.target)) for c in cl.values())
    print("场景 %d：完整覆盖 1–120 的臂 %d 个 ⇒ 独立候选 %d 个 ｜R=%d ｜kmax=%d\n"
          % (a.scene, len(arms), len(cand), a.rep, a.kmax))
    if not cand:
        return 1

    def pick(sel, idxs):
        out = []
        for i in idxs:
            best = min((arms[t][i] for t in sel), key=lambda r: abs(r[0] - a.target))
            out.append(best)
        return out

    sw_rep, win_rep, st_rep, per_piece = [], [], [], [[] for _ in range(120)]
    chosen_all = {}
    for r in range(a.rep):
        rng = random.Random(r)
        idx = list(range(120))
        rng.shuffle(idx)
        tr, te = idx[:60], idx[60:]
        sel = []
        for _ in range(a.kmax):
            best, bv = None, -1.0
            for t in cand:
                if t in sel:
                    continue
                p = pick(sel + [t], tr)
                v = sum(1 for x in p if x[1] and x[2]) / len(p)
                if v > bv:
                    best, bv = t, v
            sel.append(best)
        if r == 0:
            chosen_all[r] = list(sel)
        p = pick(sel, te)
        sw_rep.append(sum(1 for x in p if x[1] and x[2]) / 60)
        win_rep.append(sum(1 for x in p if x[2]) / 60)
        st_rep.append(sum(1 for x in p if x[1]) / 60)
        for k, i in enumerate(te):
            per_piece[i].append(p[k])

    def per_piece_rate(fn):
        vals = [fn(v) for v in per_piece]
        return st.mean(vals), vals

    sw_mean, sw_vals = per_piece_rate(lambda v: sum(1 for x in v if x[1] and x[2]) / len(v))
    win_mean, win_vals = per_piece_rate(lambda v: sum(1 for x in v if x[2]) / len(v))
    st_mean, st_vals = per_piece_rate(lambda v: sum(1 for x in v if x[1]) / len(v))

    def boot_ci(vals):
        rng = random.Random(12345)
        ms = [st.mean([vals[rng.randrange(len(vals))] for _ in vals]) for _ in range(a.boot)]
        ms.sort()
        return ms[int(0.025 * a.boot)], ms[int(0.975 * a.boot)]

    print("（a）200 次测试侧均值：∧ %.1f%% ｜落窗 %.1f%% ｜严格 %.1f%%"
          % (100 * st.mean(sw_rep), 100 * st.mean(win_rep), 100 * st.mean(st_rep)))
    lo_w, hi_w = boot_ci(win_vals)
    lo_s, hi_s = boot_ci(sw_vals)
    print("（b）逐篇平均（n=120）：∧ %.1f%%（95%%CI %.1f–%.1f）｜落窗 %.1f%%（**95%%CI %.1f–%.1f**，人类 %.1f%%）｜严格 %.1f%%（%.1f–%.1f）"
          % (100 * sw_mean, 100 * lo_s, 100 * hi_s, 100 * win_mean, 100 * lo_w, 100 * hi_w,
             100 * HUMAN_WIN, 100 * st_mean, 100 * lo_s, 100 * hi_s))
    p = win_mean
    mde = 2.8 * ((p * (1 - p) / 120 + HUMAN_WIN * (1 - HUMAN_WIN) / 300)) ** 0.5
    print("（c）MDE（n=120 vs 人类 300，p=%.3f）= **%.1fpp**；落窗 − 人类 = **%+.1fpp**"
          % (p, 100 * mde, 100 * (p - HUMAN_WIN)))
    verdict = ("可断言超过人类（CI 下界 %.1f%% > 51.3%%）" % (100 * lo_w)
               if lo_w > HUMAN_WIN else "未能证明（CI 覆盖 51.3%）")
    print("⇒ **判定：%s**" % verdict)
    print("⇒ 首次切分选出的底稿：%s" % " + ".join(chosen_all[0]))

    dst = os.path.join(ROOT, "results", "qa_cv_rep_s%d.json" % a.scene)
    json.dump(dict(scene=a.scene, kmax=a.kmax, rep=a.rep,
                   mean_sw=round(st.mean(sw_rep), 4), mean_win=round(st.mean(win_rep), 4),
                   mean_strict=round(st.mean(st_rep), 4),
                   piece_sw=round(sw_mean, 4), piece_win=round(win_mean, 4),
                   piece_strict=round(st_mean, 4),
                   ci_win=[round(lo_w, 4), round(hi_w, 4)], ci_sw=[round(lo_s, 4), round(hi_s, 4)],
                   mde=round(mde, 4), verdict=verdict, chosen0=chosen_all[0]),
              open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→", os.path.relpath(dst, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
