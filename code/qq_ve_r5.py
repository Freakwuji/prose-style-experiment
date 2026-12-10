# -*- coding: utf-8 -*-
"""`plans/995` R5「短句化」：**反过来**——把长小句切开，看判官侧的识破率会不会真的降。

`plans/994` 的臂间关系（n=6 臂，谨慎）指向一个和直觉相反的方向：
**小句越长越像机器**（Spearman +0.943），而被判成真人的臂小句长 **8.45**、人类 9.75、最易识破的臂 **10.46**。
`plans/989` 的 R3（逗号合并）把句子**变长**，方向上是在往"更容易被识破"走。

R5 做的是相反的事：**在长小句内部插一个逗号**（只加一个「，」，不加任何字、不删任何字）。
插入位置只挑**连接/介词**前面（但/而/却/就/才/又/并/且/于是/所以/因为/如果/虽然/当/等/并/把/被/向/从/给/让/使），
且要求左右各至少 3 个汉字——避免切出「，的」这种碎句。

    python -X utf8 code/qq_ve_r5.py [--docs 300]
输出 `results/qq_ve_r5.json`。0 calls。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import random
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D                       # noqa: E402
from band_twoside import feat                 # noqa: E402
from qq_ve_rewrite_r23 import metrics         # noqa: E402

OUT = os.path.join(ROOT, "results", "qq_ve_r5.json")
POOL = os.path.join(ROOT, "results", "pool_n19")
FEAT = os.path.join(ROOT, "results", "qa_arm_features.json")
HUMAN_DIR = os.path.join(POOL, "a_human_pub_3a")
PARA = re.compile(r"(\n\s*\n)")
SPLIT = re.compile(r"([，、；。！？…])")
CONN = "但而却就才又并且于是所以因为如果虽然当等把被向从给让使"
MIN_CJK = 14          # 只切这么长以上的小句
SEED = 20261211


def cjk_len(s):
    return len(re.findall(r"[\u4e00-\u9fff]", s))


def split_clause(cl):
    """在一个长小句里找一个可插入逗号的位置（连接词前），找不到就返回 None。"""
    if cjk_len(cl) < MIN_CJK:
        return None
    cnt = 0
    for i, ch in enumerate(cl):
        if "\u4e00" <= ch <= "\u9fff":
            cnt += 1
            if ch in CONN and cnt >= 4:
                left = cjk_len(cl[:i])
                right = cjk_len(cl[i:])
                if left >= 3 and right >= 3:
                    return cl[:i] + "，" + cl[i:]
    return None


def rewrite_r5(text, dose=1.0, rnd=None):
    n_t = n_r = 0
    toks = PARA.split(text)
    for k in range(0, len(toks), 2):
        par = toks[k]
        if not D.hz(par):
            continue
        ss = D.sents_of(par)
        new = []
        for s in ss:
            parts = SPLIT.split(s)
            changed = False
            for i in range(0, len(parts), 2):
                cl = parts[i]
                if cjk_len(cl) < MIN_CJK:
                    continue
                n_t += 1
                if dose < 1.0 and rnd is not None and rnd.random() >= dose:
                    continue
                nc = split_clause(cl)
                if nc:
                    parts[i] = nc
                    n_r += 1
                    changed = True
            if changed:
                new.append("".join(parts))
            else:
                new.append(s)
        out = par
        for old, nw in zip(ss, new):
            if old == nw:
                continue
            i = out.find(old)
            if i >= 0:
                out = out[:i] + nw + out[i + len(old):]
        toks[k] = out
    return "".join(toks), n_t, n_r


def sample(n):
    arms = sorted(json.load(open(FEAT, encoding="utf-8"))["arms"])
    per = max(1, n // max(1, len(arms)))
    out = []
    for a in arms:
        out += sorted(glob.glob(os.path.join(POOL, a, "s*c*.md")))[:per]
    return out[:n]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", type=int, default=300)
    a = ap.parse_args()
    hm = []
    for p in sorted(glob.glob(os.path.join(HUMAN_DIR, "s1c*.md"))):
        t = open(p, encoding="utf-8-sig").read()
        f = feat(t)
        if f["len"] >= 600:
            hm.append((f, metrics(t)))
    human = {"clause_len": round(st.median([m["clause_len"] for _, m in hm]), 2),
             "comma": round(st.median([m["comma_per_1k"] for _, m in hm]), 2),
             "Bc": round(st.median([f["Bc"] for f, _ in hm]), 3),
             "ci": round(st.median([f["ci"] for f, _ in hm]), 3)}
    paths = sample(a.docs)
    print("人类中位：小句长 %.2f ｜ 逗号 %.2f ｜ Bc %.2f ｜ ci %.2f\n"
          % (human["clause_len"], human["comma"], human["Bc"], human["ci"]))
    rows = {}
    for d in (0.0, 0.2, 0.35, 0.5, 0.7, 1.0):
        cl, cp, bc, ci, rate = [], [], [], [], []
        for i, p in enumerate(paths):
            t = open(p, encoding="utf-8-sig").read()
            tx, nt, nr = (t, 0, 0) if d == 0.0 else rewrite_r5(t, dose=d, rnd=random.Random(SEED + i))
            f = feat(tx)
            m = metrics(tx)
            cl.append(m["clause_len"])
            cp.append(m["comma_per_1k"])
            bc.append(f["Bc"])
            ci.append(f["ci"])
            if nt:
                rate.append(100.0 * nr / nt)
        rows["R5_%.2f" % d] = {"clause_len": round(st.median(cl), 2), "comma": round(st.median(cp), 2),
                               "Bc": round(st.median(bc), 3), "ci": round(st.median(ci), 3),
                               "rewrite_rate_pct": round(st.fmean(rate), 1) if rate else 0.0}
        r = rows["R5_%.2f" % d]
        print("R5_%.2f ｜ 小句长 %5.2f ｜ 逗号 %5.2f ｜ Bc %5.2f ｜ ci %5.2f ｜ 切分率 %5.1f%%"
              % (d, r["clause_len"], r["comma"], r["Bc"], r["ci"], r["rewrite_rate_pct"]))
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"schema": "qq_ve_r5/1", "human_medians": human,
                             "n_docs": len(paths), "rows": rows}, ensure_ascii=False, indent=1) + "\n")
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
