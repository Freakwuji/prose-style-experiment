# -*- coding: utf-8 -*-
"""`plans/955`：**协议 v2 格式预检**（5 calls）——判官线的最后一道门。

样本 = `plans/951` 里**解析失败**的硬样本 B04/B05/B06/B07 + 当初成功过的 B20。
协议 v2 = 行首只能一行 JSON + `max_tokens=2048` + 解析兜底（主解析与兜底分开计数）。
判据 P1/P2/P3 与总判见 `plans/955`。

用法：
    python -X utf8 code/qa_judge_pre955.py --dry
    python -X utf8 code/qa_judge_pre955.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_v5_lexical as LEX                      # noqa: E402
from qa_judge929 import call                       # noqa: E402
from qa_judge_count951 import ASK, parse, gold     # noqa: E402

SRC = os.path.join(ROOT, "results", "qa_judge_count951.json")
OUT = os.path.join(ROOT, "results", "qa_judge_pre955.json")
PICK = ["B04", "B05", "B06", "B07", "B20"]
HARD = "\n\n**输出要求（硬性）：第一行必须且只能是一行 JSON，不得输出任何解释、不得逐句分析、不得复述正文。**"
FB = [r'总[计共]\s*[：:为]?\s*(\d+)', r'共(?:出现|计)?\s*(\d+)\s*次']


def parse2(txt):
    """返回 (count, 方式)：主解析 JSON / 兜底 / 失败。"""
    c = parse(txt)
    if c is not None:
        return c, "主解析"
    for pat in FB:
        m = re.search(pat, txt or "")
        if m:
            return int(m.group(1)), "兜底"
    return None, "失败"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    src = json.load(open(SRC, encoding="utf-8"))
    by = {r["gid"]: r for r in src["B"]}
    recs = []
    for gid in PICK:
        r = by[gid]
        t = r["text"]
        g = gold(t)
        recs.append(dict(gid=gid, gold=g[0], n=g[1], was=r.get("count"), text=t))
    print("样本：%s ｜ 金标准 %s ｜ 951 当时读数 %s" %
          (PICK, [r["gold"] for r in recs], [r["was"] for r in recs]))
    if a.dry:
        for r in recs:
            print("  ", r["gid"], "汉字", r["n"], "金标准", r["gold"], "951:", r["was"])
        return
    for r in recs:
        prompt = ASK % (len(LEX.CLICHE), "、".join(LEX.CLICHE), r["text"]) + HARD
        txt, err, lc, lr = call("glm", prompt, max_tokens=2048, want_len=True)
        c, how = parse2(txt)
        r["count"], r["how"], r["err"] = c, how, err
        r["len_content"], r["len_reason"], r["raw"] = lc, lr, (txt or "")[-160:]
        print("  %s → count=%s（%s）金标准=%d content=%d reasoning=%d err=%r" %
              (r["gid"], r["count"], r["how"], r["gold"], r["len_content"], r["len_reason"], r["err"]),
              flush=True)
    okp = [r for r in recs if r["count"] is not None]
    main_ok = [r for r in recs if r["how"] == "主解析"]
    hit = [r for r in recs if r["count"] is not None and r["count"] == r["gold"]]
    medlen = st.median(r["len_content"] for r in recs)
    p1, p2, p3 = len(okp) >= 4, len(main_ok) >= 3 and len(hit) >= 3, medlen < 180
    print("-" * 84)
    print("P1 可解析率：%d/5 ⇒ %s ｜ P2 主解析 %d/5 且金标准一致 %d/5 ⇒ %s" %
          (len(okp), "✅" if p1 else "❌", len(main_ok), len(hit), "✅" if p2 else "❌"))
    print("P3 content 长度中位数 %.0f（阈 <180）⇒ %s" % (medlen, "✅" if p3 else "❌"))
    print("总判：P1 %s ∧ P2 %s ⇒ %s" % ("✅" if p1 else "❌", "✅" if p2 else "❌",
          "**协议 v2 通过 ⇒ 允许按 plans/951 原判据跑 48 calls 正式批**" if (p1 and p2)
          else "**P1 不成立 ⇒ 判官线永久终止：该路由无法在可控预算内稳定输出结构化结果（结构性结论，非工程问题）**"))
    json.dump({"records": recs, "P1": p1, "P2": p2, "P3": p3, "pass": bool(p1 and p2),
               "parsed": len(okp), "main": len(main_ok), "hit": len(hit),
               "median_content": medlen},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("→ results/qa_judge_pre955.json（用量 5/5 calls）")


if __name__ == "__main__":
    main()
