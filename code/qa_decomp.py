# -*- coding: utf-8 -*-
"""`plans/809`：**「超过人类落窗」的分解**——同一批切分下比较三种"选一篇"的规则。

R1 择近（\u007c字数−786\u007c 最小）· R2 随机（30 次平均）· R3 存在（k 篇里至少一篇落窗）· 单篇（k=1）。
与 `qa_cv_rep.py` 完全同一切分（R=200、训练/测试各 60、训练侧贪心 k=10）。

**0 calls**。用法：python -X utf8 code/qa_decomp.py --scene 1 --kmax 10 --rep 200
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
HUMAN = 0.513


def gates(t):
    n = G.CJK(t)
    v = BS.feat(t)["O3c"]
    c = cue_c3(t)[0]
    lg, ib, c3 = GATE[0] <= n <= GATE[1], BAND[0] <= v <= BAND[1], c == 0
    return n, bool(lg and c3 and ib), bool(WIN[0] <= n <= WIN[1])


def boot_ci(vals, boot=1000, seed=999):
    rng = random.Random(seed)
    ms = sorted(st.mean([vals[rng.randrange(len(vals))] for _ in vals]) for _ in range(boot))
    return ms[int(0.025 * boot)], ms[int(0.975 * boot)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--kmax", type=int, default=10)
    ap.add_argument("--rep", type=int, default=200)
    ap.add_argument("--target", type=int, default=786)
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
    print("场景 %d：臂 %d ⇒ 独立候选 %d ｜R=%d ｜k=%d\n" % (a.scene, len(arms), len(cand), a.rep, a.kmax))
    if not cand:
        return 1

    R1, R2, R3, ONE, R2sw = ([[] for _ in range(120)] for _ in range(5))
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
                p = [min((arms[x][i] for x in sel + [t]), key=lambda z: abs(z[0] - a.target)) for i in tr]
                v = sum(1 for x in p if x[1] and x[2]) / len(p)
                if v > bv:
                    best, bv = t, v
            sel.append(best)
        rng2 = random.Random(1000 + r)
        for j, i in enumerate(te):
            drafts = [arms[t][i] for t in sel]
            closest = min(drafts, key=lambda z: abs(z[0] - a.target))
            R1[i].append(closest)
            R3[i].append(1.0 if any(z[2] for z in drafts) else 0.0)
            samp = [drafts[rng2.randrange(len(drafts))] for _ in range(30)]
            for s in samp:
                R2[i].append(s)
                R2sw[i].append(1.0 if (s[1] and s[2]) else 0.0)
        one = sel[0]
        for i in te:
            ONE[i].append(arms[one][i])

    def rate(buckets, key):
        vals = [st.mean([1.0 if key(z) else 0.0 for z in buckets[i]]) for i in range(120)]
        lo, hi = boot_ci(vals)
        return st.mean(vals), lo, hi

    r1w = rate(R1, lambda z: z[2])
    r2w = rate(R2, lambda z: z[2])
    r3w = rate(R3, lambda z: z > 0.5)
    one_w = rate(ONE, lambda z: z[2])
    r1s = rate(R1, lambda z: z[1] and z[2])
    r2s = rate(R2, lambda z: z[1] and z[2])
    r2str = rate(R2, lambda z: z[1])

    print("规则            落窗（95%CI）               ∧              严格")
    print("R1 择近   %5.1f%%（%5.1f–%5.1f）  %5.1f%%         %5.1f%%"
          % (100 * r1w[0], 100 * r1w[1], 100 * r1w[2], 100 * r1s[0], 100 * r1s[1] * 0 + 100 * rate(R1, lambda z: z[1])[0]))
    print("R2 随机   %5.1f%%（%5.1f–%5.1f）  %5.1f%%         %5.1f%%"
          % (100 * r2w[0], 100 * r2w[1], 100 * r2w[2], 100 * r2s[0], 100 * r2str[0]))
    print("R3 存在   %5.1f%%（上界）" % (100 * r3w[0]))
    print("单篇 k=1  %5.1f%%（%5.1f–%5.1f）" % (100 * one_w[0], 100 * one_w[1], 100 * one_w[2]))
    print("\n人类 %5.1f%%" % (100 * HUMAN))
    print("R2 − 人类 = **%+.1fpp**；R1 − R2 = **%+.1fpp**；单篇 → R2 = **%+.1fpp**"
          % (100 * (r2w[0] - HUMAN), 100 * (r1w[0] - r2w[0]), 100 * (r2w[0] - one_w[0])))
    verdict = ("生成器本身优于人类（R2 ≥ 人类+10pp 且 CI 下界 > 50%）" if
               (r2w[0] - HUMAN >= 0.10 and r2w[1] > HUMAN) else
               ("优势全部来自多稿择优（R2 与人类持平、R1 高 ≥10pp）" if
                (abs(r2w[0] - HUMAN) < 0.05 and (r1w[0] - r2w[0]) >= 0.10) else "介于两者之间"))
    print("⇒ **判定：%s**" % verdict)

    dst = os.path.join(ROOT, "results", "qa_decomp_s%d.json" % a.scene)
    json.dump(dict(scene=a.scene, kmax=a.kmax, rep=a.rep,
                   R1_win=round(r1w[0], 4), R1_ci=[round(r1w[1], 4), round(r1w[2], 4)],
                   R2_win=round(r2w[0], 4), R2_ci=[round(r2w[1], 4), round(r2w[2], 4)],
                   R3_win=round(r3w[0], 4), one_win=round(one_w[0], 4),
                   R1_sw=round(r1s[0], 4), R2_sw=round(r2s[0], 4),
                   R1_strict=round(rate(R1, lambda z: z[1])[0], 4),
                   R2_strict=round(r2str[0], 4), verdict=verdict),
              open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→", os.path.relpath(dst, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
