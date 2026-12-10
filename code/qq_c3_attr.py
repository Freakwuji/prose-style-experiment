# -*- coding: utf-8 -*-
"""`plans/981` G1：**`C3`（词语顶针）归因**——干净稿 −18.7pp 由哪几类顶针承担（0 calls）。

`C3` 的定义（`code/cue_detect.py::cue_c3`）：段内相邻小句 **尾-首重叠**；
`k≥2` 一律计入，`k==1` 仅在重叠字**不是停用词**时计入。`C3 == 0` 即「干净稿」的必要条件之一。

本工具把命中**按重叠长度分型**（k=1 / k≥2），回答：
  ① 人类（三作者臂 300）与 AI（98 臂 9 426）的顶针**密度**（每千汉字、每小句）差多少；
  ② `C3>0` 的那部分里，**只有 k=1** 与 **含 k≥2** 各占多少（可加分解 −18.7pp）；
  ③ 常被顶针的词是什么（只看频率前若干，不引用正文）；
  ④ 现有 A 线修法（`plans/532` 的「接缝清单守卫」）在臂名带 guard 的臂上把 `C3==0` 抬到多少。

    python -X utf8 code/qq_c3_attr.py
输出 `results/qq_c3_attr.json`。只读、0 calls、不改任何规则。
"""
from __future__ import annotations

import glob
import json
import os
import re
import statistics as st
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from cue_detect import cue_c3          # noqa: E402
CJK = re.compile(r"[一-鿿]")


def hz(t):
    return len(CJK.findall(t))

OUT = os.path.join(ROOT, "results", "qq_c3_attr.json")
HUMAN_ARM = os.path.join(ROOT, "results", "pool_n19", "a_human_pub_3a")
AI_ROOT = os.path.join(ROOT, "results", "pool_n19")
EX_RE = re.compile(r"^(.*) ‖(\d+)‖ (.*)$")


def read(p):
    return open(p, encoding="utf-8-sig").read()


def doc_stat(text):
    """返回 (命中数, 小句数, 汉字数, {k: 次数}, 命中词列表)。"""
    n, den, ex = cue_c3(text)
    ks, words = Counter(), []
    for e in ex:
        m = EX_RE.match(e)
        if not m:
            continue
        k = int(m.group(2))
        ks[k] += 1
        tail = m.group(1)          # a[-4:]
        words.append(tail[-k:])
    return n, den, hz(text), ks, words


def agg(rows, label):
    """rows: list of dict(n, den, cjk, ks, words)"""
    N = max(len(rows), 1)
    hit_docs = [r for r in rows if r["n"] > 0]
    only1 = [r for r in hit_docs if max(r["ks"]) == 1]
    has2 = [r for r in hit_docs if max(r["ks"]) >= 2]
    per_k = Counter()
    for r in rows:
        per_k.update(r["ks"])
    tot_hit = sum(per_k.values()) or 1
    words = Counter()
    for r in rows:
        words.update(r["words"])
    out = {
        "n_docs": len(rows),
        "c3_zero_pct": round(100.0 * sum(1 for r in rows if r["n"] == 0) / N, 1),
        "c3_pos_pct": round(100.0 * len(hit_docs) / N, 1),
        "only_k1_pct": round(100.0 * len(only1) / N, 1),
        "has_k2plus_pct": round(100.0 * len(has2) / N, 1),
        "hits_per_1k_cjk": round(1000.0 * sum(r["n"] for r in rows) / max(sum(r["cjk"] for r in rows), 1), 2),
        "hits_per_100_clause": round(100.0 * sum(r["n"] for r in rows) / max(sum(r["den"] for r in rows), 1), 2),
        "mean_hits_per_doc": round(st.fmean([r["n"] for r in rows]), 2),
        "median_hits_per_doc": st.median([r["n"] for r in rows]),
        "k_share": {str(k): round(100.0 * v / tot_hit, 1) for k, v in sorted(per_k.items())},
        "top_words": [[w, c] for w, c in words.most_common(15)],
    }
    print("%-6s n=%5d ｜ C3=0 %5.1f%% ｜ C3>0 %5.1f%% =（仅k=1 %5.1f%% + 含k≥2 %5.1f%%）"
          " ｜ 每千字 %.2f ｜ 每百小句 %.2f ｜ 每篇均值 %.2f 中位 %s"
          % (label, out["n_docs"], out["c3_zero_pct"], out["c3_pos_pct"], out["only_k1_pct"],
             out["has_k2plus_pct"], out["hits_per_1k_cjk"], out["hits_per_100_clause"],
             out["mean_hits_per_doc"], out["median_hits_per_doc"]))
    print("       k 分布 %s" % out["k_share"])
    print("       高频顶针词 %s" % ", ".join("%s×%d" % (w, c) for w, c in out["top_words"][:10]))
    return out


def main() -> int:
    # ── 人类 ──────────────────────────────────────────────────────
    hum = []
    for p in sorted(glob.glob(os.path.join(HUMAN_ARM, "s1c*.md"))):
        n, den, cjk, ks, words = doc_stat(read(p))
        hum.append({"n": n, "den": den, "cjk": cjk, "ks": ks, "words": words})

    # ── AI：逐臂 ──────────────────────────────────────────────────
    feat = json.load(open(os.path.join(ROOT, "results", "qa_arm_features.json"), encoding="utf-8"))
    KNOWN = sorted(feat["arms"])
    arms = {}
    for name in KNOWN:
        d = os.path.join(AI_ROOT, name)
        if not os.path.isdir(d):
            continue
        rows = []
        for p in sorted(glob.glob(os.path.join(d, "s*c*.md"))):
            n, den, cjk, ks, words = doc_stat(read(p))
            rows.append({"n": n, "den": den, "cjk": cjk, "ks": ks, "words": words})
        if rows:
            arms[name] = rows
    allai = [r for v in arms.values() for r in v]
    print("人类 %d 篇 ｜ AI %d 臂 %d 篇\n" % (len(hum), len(arms), len(allai)))

    H = agg(hum, "人类")
    A = agg(allai, "AI")

    # ── 可加分解 ──────────────────────────────────────────────────
    print("\n① 干净稿差距的可加分解（C3>0 率拆成 仅k=1 + 含k≥2）")
    d_any = round(A["c3_pos_pct"] - H["c3_pos_pct"], 1)
    d1 = round(A["only_k1_pct"] - H["only_k1_pct"], 1)
    d2 = round(A["has_k2plus_pct"] - H["has_k2plus_pct"], 1)
    print("  C3>0：AI %.1f%% − 人类 %.1f%% = **%+.1fpp** ＝ 仅k=1 %+.1fpp ＋ 含k≥2 %+.1fpp"
          % (A["c3_pos_pct"], H["c3_pos_pct"], d_any, d1, d2))

    # ── 逐臂：现有修法（guard）效果 ───────────────────────────────
    print("\n② 臂级 `C3==0` 率（按是否 guard / 及其余）")
    rows = []
    for name, v in arms.items():
        z = 100.0 * sum(1 for r in v if r["n"] == 0) / len(v)
        rows.append({"arm": name, "n": len(v), "c3_zero_pct": round(z, 1),
                     "hits_per_1k": round(1000.0 * sum(r["n"] for r in v) / max(sum(r["cjk"] for r in v), 1), 2),
                     "guard": ("guard" in name.lower())})
    rows.sort(key=lambda r: -r["c3_zero_pct"])
    g = [r for r in rows if r["guard"]]
    ng = [r for r in rows if not r["guard"]]
    print("  guard 臂 %d 个：C3=0 中位 %.1f%%（范围 %.1f–%.1f）" %
          (len(g), st.median([r["c3_zero_pct"] for r in g]) if g else 0,
           min([r["c3_zero_pct"] for r in g], default=0), max([r["c3_zero_pct"] for r in g], default=0)))
    print("  非 guard 臂 %d 个：C3=0 中位 %.1f%%" % (len(ng), st.median([r["c3_zero_pct"] for r in ng])))
    print("  C3=0 率最高 6 臂：%s" % "｜".join("%s %.0f%%" % (r["arm"], r["c3_zero_pct"]) for r in rows[:6]))

    # ── 题面族 ────────────────────────────────────────────────────
    fam = {}
    for name, v in arms.items():
        m = re.search(r"_(s[1-4])(?:_|$)", name)
        if m:
            fam.setdefault(m.group(1), []).extend(v)
    print("\n③ 题面族（AI）")
    famres = {}
    for k in sorted(fam):
        sub = fam[k]
        z = 100.0 * sum(1 for r in sub if r["n"] == 0) / len(sub)
        h = 1000.0 * sum(r["n"] for r in sub) / max(sum(r["cjk"] for r in sub), 1)
        famres[k] = {"n": len(sub), "c3_zero_pct": round(z, 1), "hits_per_1k": round(h, 2)}
        print("  %s n=%4d ｜ C3=0 %5.1f%% ｜ 每千字 %.2f" % (k, len(sub), z, h))

    res = {"schema": "qq_c3_attr/1",
           "note": "G1（plans/981）：C3 顶针按重叠长度分型的人类/AI 归因。只读，不改规则。",
           "def": "cue_detect.cue_c3：段内相邻小句尾-首重叠，k≥2 必计，k==1 仅当两字非停用词",
           "human": H, "ai": A,
           "decomposition_pp": {"c3_pos_diff": d_any, "only_k1_diff": d1, "has_k2plus_diff": d2},
           "arms": rows, "families": famres,
           "existing_fix": {"src": "plans/532 ① 接缝清单守卫：把 cue_c3 算出的 25 处顶针接缝写进提示词",
                            "reported": "C3 相对 −71~82%；成品率 +14.2~+30.3pp；配对 z 6.1–10.9；p<0.001",
                            "guard_arms": [r["arm"] for r in g]}}
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, indent=1) + "\n")
    print("\n✔ 已写", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
