# -*- coding: utf-8 -*-
"""F1（分句数/句）是真特征还是句长的投影？（`plans/366` 预注册的执行脚本，零调用）

量：
  F1  = mean(分句数/句)                     —— plans/364 的原量
  C2' = mean(该句汉字数 / 该句分句数)        —— 长度归一化后的「每分句字数」
  另报 mean(句长) 直接证据

判据（`plans/366` §三，写死）：|Δ(C2')|>MDE ⇒ F1 有独立信息；否则 F1 可由句长解释（降级）。

用法：python -X utf8 code/qa_clause_len_check.py
"""
from __future__ import annotations

import json
import math
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K  # noqa: E402
from build_pool_specs import human_anchors  # noqa: E402
import qa_intra as Q  # noqa: E402

CL = re.compile(r"[，、；]")


def per_doc(text: str):
    ss = K.split_sents(text)
    if len(ss) < 3:
        return None
    cls, lens = [], []
    for s in ss:
        c = max(1, len([x for x in CL.split(s) if K.hz(x)]))
        L = len(K.hz(s))
        if L < 1:
            continue
        cls.append(c)
        lens.append(L)
    if len(cls) < 3:
        return None
    f1 = st.mean(cls)
    c2p = st.mean(L / c for L, c in zip(lens, cls))
    return dict(F1=f1, C2p=c2p, sent_len=st.mean(lens))


def summ(vals):
    xs = [v for v in vals if v is not None]
    if len(xs) < 3:
        return None
    sd = st.stdev(xs)
    return dict(n=len(xs), mean=st.mean(xs), sd=sd, median=st.median(xs))


def cmp_(g, h):
    if not g or not h:
        return None
    d = g["mean"] - h["mean"]
    mde = 2.8 * math.sqrt(g["sd"] ** 2 / g["n"] + h["sd"] ** 2 / h["n"])
    return dict(delta=d, mde=mde, z=(abs(d) / mde if mde else 0.0), differ=bool(mde and abs(d) > mde))


def main() -> int:
    hum = [per_doc(t) for t in human_anchors()]
    g = Q.gen_docs()
    gen = [per_doc(t) for sc in g for t in g[sc]]

    H = {k: summ([x[k] for x in hum if x]) for k in ("F1", "C2p", "sent_len")}
    G = {k: summ([x[k] for x in gen if x]) for k in ("F1", "C2p", "sent_len")}
    C = {k: cmp_(G[k], H[k]) for k in ("F1", "C2p", "sent_len")}

    print("%-10s %22s %22s %10s %9s %6s %s"
          % ("量", "人类", "生成", "Δ", "MDE", "z", "判决"))
    LAB = {"F1": "分句数/句", "C2p": "汉字/分句", "sent_len": "句长(汉字)"}
    for k in ("sent_len", "F1", "C2p"):
        h, gg, c = H[k], G[k], C[k]
        print("%-10s %8.3f(n=%d,SD%5.3f) %8.3f(n=%d,SD%5.3f) %+10.3f %9.3f %6.2f %s"
              % (LAB[k], h["mean"], h["n"], h["sd"], gg["mean"], gg["n"], gg["sd"],
                 c["delta"], c["mde"], c["z"], "✅ 不同" if c["differ"] else "❌ 未能证明"))

    print("\n--- 判决（`plans/366` §三）---")
    if C["C2p"]["differ"]:
        print("✅ **F1 有独立信息**：汉字/分句也显著不同（Δ=%+.3f 字/分句，MDE=%.3f）"
              "⇒ 分句长度本身在变，`plans/364` 的 F1 结论**成立且可保留**。"
              % (C["C2p"]["delta"], C["C2p"]["mde"]))
    else:
        print("❌ **F1 可由句长解释**：汉字/分句无显著差异（Δ=%+.3f，MDE=%.3f）"
              "⇒ `plans/364` 的 F1 结论**降级**为「句长差异在分句计数上的投影」，"
              "不得再当作句内结构特征引用。" % (C["C2p"]["delta"], C["C2p"]["mde"]))
    sl = C["sent_len"]
    print("\n直接证据：人类句长 %.2f 字 vs 生成 %.2f 字（Δ=%+.2f，MDE=%.2f，%s）"
          % (H["sent_len"]["mean"], G["sent_len"]["mean"], sl["delta"], sl["mde"],
             "超 MDE" if sl["differ"] else "未超 MDE"))
    # 若句长也超 MDE 且汉字/分句未超，说明 F1 完全可由句长解释
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
