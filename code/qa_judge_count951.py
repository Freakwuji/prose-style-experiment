# -*- coding: utf-8 -*-
"""`plans/951`：**单篇报数式陈词计数器**（无比较 ⇒ 无位置可言），金标准 = 词表多重计数。

组：B 基线 24 段（每段 = 三篇**不同篇**的交付稿用全角空格拼接，随机抽不许挑）、
    D 退化 12 段（B 中随机 12 段机械插入 3 个词表词）、R 重测 12 段（B 中原样再问一次）。
判据 S0–S5 与总判见 `plans/951`；复测一律走交付口径 `delivery()`（`A584`）。

用法：
    python -X utf8 code/qa_judge_count951.py --dry
    python -X utf8 code/qa_judge_count951.py --workers 2
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import statistics as st
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD              # noqa: E402
import qa_v5_lexical as LEX           # noqa: E402
from qa_banscrub import scrub         # noqa: E402
from qa_judge929 import call          # noqa: E402
from qa_widen_ban939 import delivery  # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
OUT = os.path.join(ROOT, "results", "qa_judge_count951.json")
CELLS = ["a_mat2_p1", "a_m2_p1m2", "a_m2_p1m3", "a_mat2_p2", "a_m2_p2m2",
         "a_m2_p2m3", "a_mat2_p3", "a_m2_p3m2", "a_m2_p3m3"]
WORDS = LEX.CLICHE
ASK = ("下面是一段中文小说正文。请**逐字找出**其中出现了下列词表里的哪些词，并**按出现次数**统计"
       "（同一个词出现多次要重复计入；只数完全相同的字面形式，不要数近义词）。\n"
       "词表（%d 个）：%s\n\n"
       "只输出一行 JSON：{\"count\": 总出现次数, \"words\": [按出现顺序列出每个命中的词，重复的重复写]}\n\n"
       "正文：\n%s\n")


def rd(p):
    return open(p, encoding="utf-8-sig").read().strip()


def gold(t):
    n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
    return sum(t.count(w) for w in WORDS), n, LEX.feats(t)["cliche"]


def gold_indep(t):
    """S0 的第二实现：由 `LEX` 密度反推（密度 × 汉字数 / 1000）。"""
    n = len(re.sub(r"[^\u4e00-\u9fff]", "", t))
    return int(round(LEX.feats(t)["cliche"] * n / 1000.0))


def deliver_body(p):
    return scrub(AD.pipe(rd(p)))[0]


def build():
    rnd = random.Random(951)
    pool = []
    for tag in CELLS:                                  # 每格取可用篇，均匀分配
        fs = []
        for k in range(1, 61):
            f2 = os.path.join(POOL, tag, "m%02d_r2c.md" % k)
            f1 = os.path.join(POOL, tag, "m%02d.md" % k)
            p = f2 if (os.path.exists(f2) and os.path.getsize(f2) > 200) else f1
            if os.path.exists(p) and os.path.getsize(p) > 200:
                fs.append((tag, p))
        rnd.shuffle(fs)
        pool.extend(fs[:8])                            # 9 格 × 8 = 72 篇，每格同权重
    rnd.shuffle(pool)
    texts = []
    for b in range(24):                                # 24 段 × 3 篇 = 72 篇，互不重复
        grp = [p2 for _, p2 in pool[b * 3:(b + 1) * 3]]
        if len(grp) < 3:
            break
        texts.append(dict(gid="B%02d" % (b + 1), group="B",
                          src="+".join(os.path.basename(x).replace(".md", "") for x in grp),
                          text="\u3000".join(deliver_body(x) for x in grp)))
    dk = rnd.sample(range(24), 12)
    D = []
    for k in dk:
        d = dict(texts[k])
        t, ws = d["text"], [rnd.choice(WORDS) for _ in range(3)]
        pos = t.find("。")
        t = (t[:pos + 1] if pos > 0 else "") + ws[0] + (t[pos + 1:] if pos > 0 else t)
        t = t + ws[1] + "。" + ws[2] + "。"
        d.update(gid="D%02d" % (k + 1), base="B%02d" % (k + 1), text=t, words=ws, group="D")
        D.append(d)
    rk = rnd.sample(range(24), 12)
    R = [dict(texts[k], gid="R%02d" % (k + 1), base="B%02d" % (k + 1), group="R") for k in rk]
    return texts, D, R


def ask(text):
    return ASK % (len(WORDS), "、".join(WORDS), text)


def parse(txt):
    if not txt:
        return None
    m = re.search(r'"?count"?\s*[:：]\s*(\d+)', txt)
    return int(m.group(1)) if m else None


def avg_rank(xs):
    out = []
    for x in xs:
        idx = [i for i, y in sorted(enumerate(xs), key=lambda z: z[1]) if xs[i] == x]
        vals = sorted(xs)
        pos = [i + 1 for i, v in enumerate(vals) if v == x]
        out.append(st.mean(pos))
    return out


def report(B, D, R, calls):
    allrec = B + D + R
    ok0 = all(d["goldc"] == d["gold2"] for d in allrec)
    print("S0 金标准双实现一致（密度反推 vs 直接多重计数）：%s（%d 段）" %
          ("✅" if ok0 else "❌ 有出入", len(allrec)))
    errs = [d["count"] - d["goldc"] for d in B if d["count"] is not None]
    mae = st.mean(abs(e) for e in errs)
    rnd = random.Random(951)
    bs = sorted(st.mean(abs(errs[rnd.randrange(len(errs))]) for _ in errs) for _ in range(2000))
    ci = (bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs))])
    s1 = mae <= 1.0 and ci[1] <= 1.5
    print("S1 测量误差：MAE = %.3f，bootstrap 95%% CI %.3f–%.3f ⇒ %s" %
          (mae, ci[0], ci[1], "✅" if s1 else "❌"))
    g = [d["goldc"] for d in B if d["count"] is not None]
    c = [d["count"] for d in B if d["count"] is not None]
    rg, rc = avg_rank(g), avg_rank(c)
    rho = (st.mean((a - st.mean(rg)) * (b - st.mean(rc)) for a, b in zip(rg, rc)) /
           (st.pstdev(rg) * st.pstdev(rc))) if st.pstdev(rg) and st.pstdev(rc) else 0.0
    print("S2 Spearman ρ = %.3f（n=%d，平均秩）⇒ %s" % (rho, len(g), "✅" if rho >= 0.60 else "❌"))
    db = {d["gid"]: d for d in B}
    deltas = [d["count"] - db[d["base"]]["count"] for d in D
              if d["count"] is not None and db[d["base"]]["count"] is not None]
    up = sum(1 for x in deltas if x > 0)
    s3 = bool(deltas) and st.median(deltas) >= 2 and up >= 9
    print("S3 退化响应：Δ 中位数 %+.1f、上升 %d/%d ⇒ %s" %
          (st.median(deltas) if deltas else 0.0, up, len(deltas), "✅" if s3 else "❌"))
    stable = sum(1 for d in R if d["count"] is not None and db[d["base"]]["count"] is not None
                 and abs(d["count"] - db[d["base"]]["count"]) <= 1)
    s4 = stable >= 10
    print("S4 自一致 |Δ|≤1：%d/%d ⇒ %s" % (stable, len(R), "✅" if s4 else "❌"))
    fail = sum(1 for d in allrec if d["count"] is None)
    fr = 100.0 * fail / len(allrec)
    print("S5 解析失败：%d/%d = %.1f%% ⇒ %s ｜ 用量 %d/60 calls" %
          (fail, len(allrec), fr, "✅" if fr <= 10 else "❌", calls))
    ok = ok0 and s1 and s3 and s4
    print("总判：S0 %s ∧ S1 %s ∧ S3 %s ∧ S4 %s ⇒ %s" %
          ("✅" if ok0 else "❌", "✅" if s1 else "❌", "✅" if s3 else "❌", "✅" if s4 else "❌",
           "**可作陈词计数弱代理（不得当文风质量）**" if ok else
           ("**只会复述词表、测不出退化 ⇒ 计数器作废**" if (s1 and not s3) else "**判官线整体关闭**")))
    json.dump({"B": B, "D": D, "R": R, "MAE": round(mae, 4),
               "boot_ci": [round(ci[0], 4), round(ci[1], 4)], "rho": round(rho, 4),
               "deltas": deltas, "up": up, "stable": [stable, len(R)], "fail": [fail, len(allrec)],
               "calls": calls, "S0": ok0, "S1": s1, "S3": s3, "S4": s4, "pass": ok,
               "words": WORDS},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ results/qa_judge_count951.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    B, D, R = build()
    for d in B + D + R:
        d["goldc"], d["goldn"], d["golddens"] = gold(d["text"])
        d["gold2"] = gold_indep(d["text"])
    print("B %d 段｜汉字 %d–%d｜金标准计数 %d–%d（中位 %.1f）｜D %d｜R %d ⇒ %d calls" %
          (len(B), min(d["goldn"] for d in B), max(d["goldn"] for d in B),
           min(d["goldc"] for d in B), max(d["goldc"] for d in B),
           st.median([d["goldc"] for d in B]), len(D), len(R), len(B) + len(D) + len(R)))
    print("S0 预检（不调 API）：双实现是否一致 =",
          all(d["goldc"] == d["gold2"] for d in B + D + R))
    if a.dry:
        for d in B[:3]:
            print("  ", d["gid"], "汉字", d["goldn"], "金标准", d["goldc"], "反推", d["gold2"], d["src"][:40])
        return
    calls = 0

    def work(d):
        txt, err = call("glm", ask(d["text"]))
        d["count"] = parse(txt)
        d["raw"] = (txt or "")[-180:]
        d["err"] = err
        return d

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        fus = [ex.submit(work, d) for d in B + D + R]
        for i, fu in enumerate(as_completed(fus), 1):
            fu.result()
            calls += 1
            if i % 12 == 0:
                print("  %d/%d" % (i, len(B) + len(D) + len(R)), flush=True)
    report(B, D, R, calls)


if __name__ == "__main__":
    main()
