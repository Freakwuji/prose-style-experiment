# -*- coding: utf-8 -*-
"""**唯一口径**：13 根轴的实现、非重叠窗口采样、KS 检验（按 plans/00-goal.md §V3.1/§V3.2）。

## 为什么要有这个文件（M-A 的「三套口径合一」）
2026-12-02 复核发现项目里同时跑着三套轴口径，同一份文本在三处得到不同数值：

| 出处 | 轴集 | 与本节的关系 |
|---|---|---|
| `code/audit_tier1.py:42` | 七轴 | 句子长度用 `len(s)`（含标点）、引号只认 `“”`、`≤4字句` 剥引号 |
| `docs/人评反馈台账.md` | 九轴 | 字面定义与上表不同，无法复算 |
| `code/make_r23_batch.py` | 三轴目标 | 用的还是**已撤回**的「人类段末<10字 = 58.6%」 |

三套口径导致「六轴全绿」这种结论换一套轴就不成立（README §二已撤回）。
本文件把口径收敛到一处：**任何人要报轴值，只能 import 这里的 `axes()`**。

## 口径（§V3.1(3)）
- 窗口 1000 字、**非重叠**、全文均匀、CJK ≥82%、至少 3 个换行；
- 句级轴剔首尾残句（1000 字硬切会切断句子，不剔除会让「超短句占比」虚高约 20pp）；
- 长度一律用 **CJK 字数**（`clean_len`），不用含标点的 `len()`——这是旧口径最大的分叉。

## 轴集
- `ALL_AXES`：13 根，`gate_calibration.py` 的打分表用这套；
- `DISPERSION_AXES`：5 根离散度轴，§V3.2 判据 1b 的轴集；
- `TIER1_AXES`：7 根，`audit_tier1.py` 用的子集（保留历史可比性，但**数值按本节重算**）。

只读模块，不写盘。
"""
from __future__ import annotations

import math
import re
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

WIN = 1000
MIN_CJK = 0.82

SENT = re.compile(r"(?<=[。！？])")
CLAUSE = re.compile(r"[^，。！？；：]+")
QUOTE = re.compile(r"[“「]([^”」]{1,2000})[”」]")
SIM = re.compile(r"像|仿佛|宛如|如同|似的|犹如|恍如|好似")
PRON_START = re.compile(r"^(他|她|它|老人|那人|这人|他们|她们|我|你)")
CJK = re.compile(r"[\u4e00-\u9fa5]")


def clean_len(s: str) -> int:
    return len(CJK.findall(s))


def axes(text: str) -> dict[str, float] | None:
    """一段文本 → 13 根轴。段级轴用全文段落，句级轴剔首尾残句。"""
    t = re.sub(r"\s", "", text)
    if not CJK.search(t):
        return None
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if clean_len(p) >= 10]
    sents = [s for s in SENT.split(t) if s]
    if len(paras) < 2 or len(sents) < 5:
        return None

    body = sents[1:-1]
    L = [clean_len(s) for s in sents]
    n = len(t)

    last_lens, last_pron = [], []
    for p in paras:
        ps = [s for s in SENT.split(re.sub(r"\s", "", p)) if s]
        if not ps:
            continue
        last = ps[-1]
        last_lens.append(clean_len(last))
        last_pron.append(1 if PRON_START.match(last) else 0)
    para_lens = [clean_len(p) for p in paras]
    if len(last_lens) < 3:
        return None
    last_mean = st.mean(last_lens)

    quotes = QUOTE.findall(t)
    quote_chars = sum(clean_len(q) for q in quotes)
    q_lens = [clean_len(x) for q in quotes for x in SENT.split(q) if x] or [0]

    three = 0
    for s in sents:
        run = 0
        for c in CLAUSE.findall(s):
            if not CJK.search(c):
                continue
            if clean_len(c) <= 8:
                run += 1
                if run == 3:
                    three += 1
                    break
            else:
                run = 0

    return {
        "n_para": float(len(paras)),
        "para_mean": n / len(paras),
        "comma_per_sent": sum(s.count("，") for s in sents) / len(sents),
        "sent_cv": st.pstdev(L) / max(st.mean(L), 1e-9),
        "short4_pct": 100 * sum(1 for x in body if clean_len(x) <= 4) / max(len(body), 1),
        "quote_pct": 100 * quote_chars / n,
        "quote_len": st.mean(q_lens),
        "sim_per1k": len(SIM.findall(t)) * 1000 / n,
        "three_short": three * 1000 / n,
        # —— 离散度五轴（§V3.2 1b 的轴集） ——
        "para_end_ratio": last_mean / max(st.mean(para_lens), 1e-9),
        "para_end_cv": st.pstdev(last_lens) / max(last_mean, 1e-9),
        "para_end_pron%": 100 * sum(last_pron) / len(last_pron),
        "para_end_short10%": 100 * sum(1 for x in last_lens if x < 10) / len(last_lens),
    }


ALL_AXES = ["n_para", "para_mean", "comma_per_sent", "sent_cv", "short4_pct",
            "quote_pct", "quote_len", "sim_per1k", "three_short",
            "para_end_ratio", "para_end_cv", "para_end_pron%", "para_end_short10%"]

DISPERSION_AXES = ["sent_cv", "para_end_ratio", "para_end_cv",
                   "para_end_pron%", "para_end_short10%"]

TIER1_AXES = ["n_para", "para_mean", "comma_per_sent", "sent_cv",
              "short4_pct", "quote_pct", "sim_per1k"]

AXIS_CN = {"n_para": "段数", "para_mean": "段均长", "comma_per_sent": "逗号/句",
           "sent_cv": "句长CV", "short4_pct": "≤4字句%", "quote_pct": "引号%",
           "quote_len": "引句长", "sim_per1k": "明喻/千字", "three_short": "三短链/千字",
           "para_end_ratio": "段末句/段均", "para_end_cv": "段末句CV",
           "para_end_pron%": "段末主语重复%", "para_end_short10%": "段末<10字%"}


def window_ok(chunk: str) -> bool:
    return len(CJK.findall(chunk)) >= MIN_CJK * WIN and chunk.count("\n") >= 3


def sample_windows(text: str, n_want: int) -> list[dict[str, float]]:
    """全文均匀、**互不重叠**地取窗口（与旧 step=400 的 60% 重叠相反）。"""
    step = max(WIN, (len(text) - WIN) // max(n_want * 2, 1))
    out, i = [], 0
    while len(out) < n_want and i < len(text) - WIN:
        chunk = text[i:i + WIN]
        i += step
        if not window_ok(chunk):
            continue
        a = axes(chunk)
        if a:
            out.append(a)
    return out


def pct(vals: list[float], p: float) -> float:
    s = sorted(vals)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def ks_2samp(a: list[float], b: list[float]) -> tuple[float, float]:
    """两样本 KS：返回 (D, 渐近 p)。

    结值必须一次推进两侧：像 para_end_pron% 这种 56% 都取 0 的轴，若在相等值时
    只推进一侧，CDF 差会被算成 0.56（实测会把同分布判成 100% 拒绝）。
    """
    a, b = sorted(a), sorted(b)
    n1, n2 = len(a), len(b)
    if n1 == 0 or n2 == 0:
        return 0.0, 1.0
    i = j = 0
    d = 0.0
    inf = float("inf")
    while i < n1 or j < n2:
        v = min(a[i] if i < n1 else inf, b[j] if j < n2 else inf)
        while i < n1 and a[i] <= v:
            i += 1
        while j < n2 and b[j] <= v:
            j += 1
        d = max(d, abs(i / n1 - j / n2))
    ne = n1 * n2 / (n1 + n2)
    lam = (math.sqrt(ne) + 0.12 + 0.11 / math.sqrt(ne)) * d
    p = 2.0 * sum((-1) ** (k - 1) * math.exp(-2 * k * k * lam * lam) for k in range(1, 101))
    return d, min(max(p, 0.0), 1.0)


def ks_perm_p(a: list[float], b: list[float], n_perm: int = 2000, seed: int = 0) -> float:
    """置换检验 p：对离散/重结值轴比渐近公式可靠（渐近 KS 假设连续分布）。"""
    import random
    d0, _ = ks_2samp(a, b)
    pool = list(a) + list(b)
    n1 = len(a)
    r = random.Random(seed)
    hits = 0
    for _ in range(n_perm):
        r.shuffle(pool)
        d, _ = ks_2samp(pool[:n1], pool[n1:])
        if d >= d0:
            hits += 1
    return (hits + 1) / (n_perm + 1)


def read_any(path: Path) -> str:
    """按 BOM → UTF-8 → GB18030 顺序解码；盘上 何夕 语料是 GB18030。"""
    b = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", errors="replace")


def sd(vals: list[float]) -> float:
    return st.pstdev(vals) if len(vals) > 1 else 0.0
