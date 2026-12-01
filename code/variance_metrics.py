# -*- coding: utf-8 -*-
"""方差族指标：句长CV / 分句长CV / 段长CV / MATTR / MTLD / 同构句率。

依据：
- 起点仓库 scripts/detect.py L101–119 的 HUMAN_REF（句长CV 人类0.54/AI0.46；
  节长CV 0.83/0.31；两句同构 5.52/8.71；三句同构 0.41/0.84；mtld 143/227）
- Reinhart PNAS 2025（Biber 特征集）、Kirk 2023（RLHF 降多样性）

注意：该仓库的 HUMAN_REF 是其本地语料的中位值，必须用本项目语料重标；
本文件只提供算子，作者基线由 run_var.py 现算。
"""
from __future__ import annotations

import re
import statistics as st
from collections import Counter

from metrics import n_chars, paragraphs, sentences
from repetition_probe import clauses

HAN = re.compile(r"[\u4e00-\u9fff]")
ALLHAN = re.compile(r"[^\u4e00-\u9fff]")


def _cv(xs: list[float]) -> float:
    xs = [x for x in xs if x > 0]
    if len(xs) < 2:
        return float("nan")
    m = st.mean(xs)
    return st.pstdev(xs) / m if m else float("nan")


def sentence_cv(t: str) -> float:
    return _cv([n_chars(s) for s in sentences(t)])


def clause_cv(t: str) -> float:
    out = []
    for s in sentences(t):
        out += [n_chars(c) for c in clauses(s)]
    return _cv(out)


def para_cv(t: str) -> float:
    return _cv([n_chars(p) for p in paragraphs(t)])


def han_only(t: str) -> str:
    return ALLHAN.sub("", t)


def mattr(t: str, w: int = 100) -> float:
    """移动平均类符形符比（字符级，窗口 w）。"""
    s = han_only(t)
    if len(s) <= w:
        return len(set(s)) / len(s) if s else float("nan")
    vals = [len(set(s[i:i + w])) / w for i in range(0, len(s) - w + 1, max(1, w // 4))]
    return st.mean(vals) if vals else float("nan")


def _mtld_one(tokens: str, th: float = 0.72) -> float:
    """MTLD 单方向：TTR 降到阈值即切段。字符级粗估（中文无分词）。"""
    if not tokens:
        return float("nan")
    segs, run, types = 0, 0, set()
    for ch in tokens:
        run += 1
        types.add(ch)
        if len(types) / run <= th:
            segs += 1
            run, types = 0, set()
    if run > 0:
        partial = (1 - len(types) / run) / (1 - th)
        return len(tokens) / (segs + partial) if (segs + partial) else float("nan")
    return len(tokens) / segs if segs else float("nan")


def mtld(t: str) -> float:
    s = han_only(t)
    a, b = _mtld_one(s), _mtld_one(s[::-1])
    return st.mean([x for x in (a, b) if x == x]) if a == a or b == b else float("nan")


LEAD = set("而他她它这那但其于是所以不过就只能还也又都才只很最太不没把被对从向于与和或我你您")


def _head_cat(s: str) -> str:
    s = s.lstrip("　 ")
    if not s:
        return "空"
    if s[0] in LEAD:
        if s[0] in "但而于是所以不过就还也又都才只":
            return "连"
        return "代"
    if s[0].isdigit() or s[0] in "一二三四五六七八九十百千万两几半":
        return "数"
    return "实"


def _shape(s: str) -> tuple:
    """句子的粗模板：起头类别 + 长度档（每 8 字一档）+ 句末标点。"""
    n = n_chars(s)
    return (_head_cat(s), min(6, n // 8), s[-1] if s else "")


def iso_per100(t: str, k: int = 2) -> float:
    """每百段中「连续 k 句同模板」的次数（k=2 或 3）。"""
    paras = [p for p in paragraphs(t) if n_chars(p) > 0]
    if not paras:
        return float("nan")
    hits = 0
    for p in paras:
        ss = [s for s in sentences(p) if n_chars(s) > 0]
        shapes = [_shape(s) for s in ss]
        for i in range(len(shapes) - k + 1):
            win = shapes[i:i + k]
            if len(set(win)) == 1:
                hits += 1
    return hits * 100.0 / len(paras)


def var_dims(t: str) -> dict:
    return {
        "句长CV": sentence_cv(t),
        "分句长CV": clause_cv(t),
        "段长CV": para_cv(t),
        "MATTR": mattr(t),
        "MTLD": mtld(t),
        "两句同构/百段": iso_per100(t, 2),
        "三句同构/百段": iso_per100(t, 3),
        "字符重复率": 1 - len(set(han_only(t))) / max(1, len(han_only(t))),
        "段数": len(paragraphs(t)),
    }
