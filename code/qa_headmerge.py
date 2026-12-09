# -*- coding: utf-8 -*-
"""`plans/894`：句首重复的**机械修复**——把"连续两句同首二字"的句对合并（。→，），
只在合并后不引入 C3 时执行。0 calls，纯后处理。

用法：
  python -X utf8 code/qa_headmerge.py            # 四场景 v5 池逐个评估
"""
import json
import os
import re
import statistics as st
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD                  # noqa: E402
import qa_v5_lexical as LEX               # noqa: E402
import band_twoside as BS                 # noqa: E402
import cue_detect                         # noqa: E402
from cohesion import split_sents          # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
SCENES = {1: ("a_w1_len2", 21, 80), 2: ("a_s2_f3", 21, 80),
          3: ("a_qwf_len3_s3", 100, 159), 4: ("a_s4_len2", 21, 80)}
BATCH = {1: "a_s1_sent950t950", 2: "a_s2_sent950t950",
         3: "a_s3_sent950t950", 4: "a_s4_sent950t950"}
TERM = "。！？…"


def head2(s):
    s = re.sub(r"^[\s「『“\"'（(]+", "", s)
    cj = re.findall(r"[\u4e00-\u9fff]", s)
    return "".join(cj[:2])


def headfix(t, max_merge=None):
    """连续两句首二字相同 ⇒ 用「，」合并；合并后若引入 C3 则放弃该次合并。"""
    ss = [s for s in split_sents(t)]
    if len(ss) < 3:
        return t, 0
    out, merges, i = [], 0, 0
    while i < len(ss):
        cur = ss[i]
        if (i + 1 < len(ss) and (max_merge is None or merges < max_merge)
                and head2(cur) and head2(cur) == head2(ss[i + 1])):
            a, b = cur.rstrip(), ss[i + 1].strip()
            if a and a[-1] in TERM:
                cand = a[:-1] + "，" + b
                trial = "".join(out) + cand + "".join(ss[i + 2:])
                if cue_detect.cue_c3(trial)[0] == 0:
                    out.append(cand)
                    merges += 1
                    i += 2
                    continue
        out.append(cur)
        i += 1
    return "".join(out), merges


def report(tag, texts):
    a_head, b_head, a_c3, b_c3, a_win, b_win = [], [], [], [], [], []
    a_ss, b_ss, a_o3, b_o3, mg = [], [], [], [], []
    for t in texts:
        t2, m = headfix(t)
        mg.append(m)
        fa, fb = LEX.feats(t), LEX.feats(t2)
        a_head.append(fa["head_share"])
        b_head.append(fb["head_share"])
        fa3, fb3 = BS.feat(t), BS.feat(t2)
        a_c3.append(int(fa3["C3"] == 0))
        b_c3.append(int(fb3["C3"] == 0))
        a_o3.append(fa3["O3c"])
        b_o3.append(fb3["O3c"])
        a_win.append(int(764 <= len(re.sub(r"[^\u4e00-\u9fff]", "", t)) <= 809))
        b_win.append(int(764 <= len(re.sub(r"[^\u4e00-\u9fff]", "", t2)) <= 809))
        a_ss.append(len([s for s in split_sents(t) if s.strip()]))
        b_ss.append(len([s for s in split_sents(t2) if s.strip()]))
    band = lambda v: 39.13 <= v <= 78.26
    n = len(texts)
    row = dict(
        n=n, merge_mean=round(st.mean(mg), 2),
        head=(round(st.mean(a_head), 4), round(st.mean(b_head), 4)),
        c3=(round(100 * st.mean(a_c3), 1), round(100 * st.mean(b_c3), 1)),
        win=(round(100 * st.mean(a_win), 1), round(100 * st.mean(b_win), 1)),
        o3band=(round(100 * sum(band(v) for v in a_o3) / n, 1),
                round(100 * sum(band(v) for v in b_o3) / n, 1)),
        sents=(round(st.mean(a_ss), 2), round(st.mean(b_ss), 2)),
        sw=(round(100 * sum(1 for i in range(n) if a_win[i] and a_c3[i] and band(a_o3[i])) / n, 1),
            round(100 * sum(1 for i in range(n) if b_win[i] and b_c3[i] and band(b_o3[i])) / n, 1)))
    print("%-4s n=%d 合并μ=%.2f | 句首重复 %.4f → %.4f | C3=0 %.1f → %.1f%% | 落窗 %.1f → %.1f%% | "
          "O3c带 %.1f → %.1f%% | ∧ %.1f → %.1f%% | 句数 %.2f → %.2f" %
          (tag, n, row["merge_mean"], row["head"][0], row["head"][1], row["c3"][0], row["c3"][1],
           row["win"][0], row["win"][1], row["o3band"][0], row["o3band"][1],
           row["sw"][0], row["sw"][1], row["sents"][0], row["sents"][1]))
    return row


out = {}
for sc, (armdir, lo, hi) in SCENES.items():
    d = os.path.join(POOL, BATCH[sc])
    texts = []
    for i in range(lo, hi + 1):
        f1 = os.path.join(d, "s%dc%02d_r1.md" % (sc, i))
        f2 = os.path.join(d, "s%dc%02d_r2.md" % (sc, i))
        src = f2 if (os.path.exists(f2) and os.path.getsize(f2) > 100) else f1
        if not os.path.exists(src):
            continue
        raw = open(src, encoding="utf-8-sig").read().strip()
        if raw:
            texts.append(AD.pipe(raw))
    out["s%d" % sc] = report("s%d" % sc, texts)
json.dump(out, open(os.path.join(ROOT, "results", "qa_headmerge.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_headmerge.json  （人类句首重复 0.3345）")
