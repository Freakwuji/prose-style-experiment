# -*- coding: utf-8 -*-
"""`plans/992` R4「状语后移」：**不加一个字**把 `ci` 抬起来。

`ci` = 以「他/她/它」开头的小句占比（人类 77.48 ＞ AI 72.55，`plans/991`）。
R1 补主语要**加字**、R3 根本不产生代词 ⇒ 两条路线都够不到人锚。但有一类小句**本来就有代词**，
只是被前置状语挡住了：`半夜他推开门` / `缓缓地，他抬起头`。把代词提到小句最前面：

    半夜他推开门  →  他半夜推开门        （不加字，只换位）
    缓缓地他抬起头 →  他缓缓地抬起头

小句因此以代词起首 ⇒ `ci` +1，**字数、句长、逗号全不变**。这就是本工具要验证的。

保护条件（避免改坏）：
  - 代词必须出现在第 1–5 个汉字位（再远就不是"被状语挡住的句首"）；
  - 代词前的前缀不得含「的/了/是/被/把/在」（这些不是可后移的状语）；
  - 前缀长度 1–4 汉字；
  - 小句已有 2 个以上代词 ⇒ 跳过（多主语，换位可能改变指代链）。

    python -X utf8 code/qq_ve_rewrite_r4.py [--docs 400]
输出 `results/qq_ve_rewrite_r4.json`。0 calls。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import random
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import defect_axes as D                              # noqa: E402
from band_twoside import feat                        # noqa: E402
from qq_ve_rewrite import bc_rate, rewrite           # noqa: E402
from qq_ve_rewrite_r23 import rewrite_r3, metrics    # noqa: E402

OUT = os.path.join(ROOT, "results", "qq_ve_rewrite_r4.json")
POOL = os.path.join(ROOT, "results", "pool_n19")
FEAT = os.path.join(ROOT, "results", "qa_arm_features.json")
HUMAN = {"bc": 3.491, "ci": 77.48, "comma": 56.40, "clause": 9.75}
PRON = "他她它"
BAD = set("的了是被把在")
PARA = __import__("re").compile(r"(\n\s*\n)")
SEED = 20261211


def _rejoin(par, ss, new_sents):
    out = par
    for old, new in zip(ss, new_sents):
        if old == new:
            continue
        i = out.find(old)
        if i >= 0:
            out = out[:i] + new + out[i + len(old):]
    return out


def _fix_clause(cl):
    """把被前置状语挡住的小句首代词提到最前。返回 (新小句, 是否改动)。"""
    h = D.hz(cl)
    if not h or h[0] in PRON:
        return cl, False
    if sum(1 for c in h if c in PRON) != 1:
        return cl, False
    k = next((i for i, c in enumerate(h) if c in PRON), None)
    if k is None or not (1 <= k <= 4):
        return cl, False
    pre = h[:k]
    if any(c in BAD for c in pre):
        return cl, False
    # 在原始小句里定位这个代词（按汉字序号）
    cnt, pos = 0, -1
    for i, c in enumerate(cl):
        if "\u4e00" <= c <= "\u9fff":
            cnt += 1
            if cnt == k + 1:
                pos = i
                break
    if pos < 0:
        return cl, False
    pre_raw = cl[:pos]
    rest = cl[pos + 1:]
    return cl[pos] + pre_raw + rest, True


def rewrite_r4(text, dose=1.0, rnd=None):
    n_t = n_r = 0
    toks = PARA.split(text)
    for k in range(0, len(toks), 2):
        par = toks[k]
        if not D.hz(par):
            continue
        ss = D.sents_of(par)
        new = []
        for s in ss:
            parts = __import__("re").split(r"([，、；])", s)
            changed = False
            for i in range(0, len(parts), 2):
                cl = parts[i]
                h = D.hz(cl)
                if not h or h[0] in PRON:
                    continue
                if sum(1 for c in h if c in PRON) == 1:
                    n_t += 1
                    if dose < 1.0 and rnd is not None and rnd.random() >= dose:
                        continue
                    nc, ok = _fix_clause(cl)
                    if ok:
                        parts[i] = nc
                        n_r += 1
                        changed = True
            new.append("".join(parts) if changed else s)
        toks[k] = _rejoin(par, ss, new)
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
    ap.add_argument("--docs", type=int, default=400)
    a = ap.parse_args()
    paths = sample(a.docs)
    print("样本 %d 篇；人类 Bc %.2f / ci %.2f / 逗号 %.2f / 小句长 %.2f\n"
          % (len(paths), HUMAN["bc"], HUMAN["ci"], HUMAN["comma"], HUMAN["clause"]))
    DOSES = (0.30, 0.35, 0.39, 0.45, 1.00)
    var = {"orig": []}
    for d in DOSES:
        var["R4_%.2f" % d] = []
        var["R4_%.2f+R3_0.39" % d] = []
    for i, p in enumerate(paths):
        t = open(p, encoding="utf-8-sig").read()
        cand = {"orig": t}
        for d in DOSES:
            r4d = rewrite_r4(t, dose=d, rnd=random.Random(SEED + i))[0]
            cand["R4_%.2f" % d] = r4d
            cand["R4_%.2f+R3_0.39" % d] = rewrite_r3(r4d, dose=0.39, rnd=random.Random(SEED + 3 + i))[0]
        r4, nt, nr = rewrite_r4(t, rnd=random.Random(SEED + i))
        for k, tx in cand.items():
            f = feat(tx)
            m = metrics(tx)
            var[k].append({"bc": f["Bc"], "ci": f["ci"], "comma": m["comma_per_1k"],
                           "clause": m["clause_len"], "c2": f["C2"], "o3c": f["O3c"]})
    out = {"schema": "qq_ve_rewrite_r4/1",
           "note": "M4（plans/992）：R4 状语后移（不加字）及其与 R1/R3 的组合；人类基线见 human_baseline",
           "n_docs": len(paths), "human_baseline": HUMAN,
           "r4_rewrite_rate_pct_first": round(100.0 * nr / max(nt, 1), 1), "rows": {}}
    print("%-22s ｜ Bc（3.49）｜ ci（77.48）｜ 逗号（56.40）｜ 小句长（9.75）" % "变体")
    for k, v in var.items():
        row = {key: round(st.fmean([x[key] for x in v]), 3) for key in v[0]}
        out["rows"][k] = row
        print("%-22s ｜ %5.2f（%+5.2f）｜ %6.2f（%+6.2f）｜ %5.2f（%+5.2f）｜ %4.2f（%+4.2f）"
              % (k, row["bc"], row["bc"] - HUMAN["bc"], row["ci"], row["ci"] - HUMAN["ci"],
                 row["comma"], row["comma"] - HUMAN["comma"], row["clause"], row["clause"] - HUMAN["clause"]))
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
