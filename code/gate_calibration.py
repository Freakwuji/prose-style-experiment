# -*- coding: utf-8 -*-
"""闸门校准 + 新轴候选（2026-12-02 批判性复核附带的可复跑脚本）。

为什么需要它：
  现役闸门 audit_tier1.py 只报告"臂是否落在人类带内"，从不报告
  **人类文本自己能不能过这道闸门**。没有这个数，就无法判断"全绿"
  是真信号还是闸门太松/太紧。本脚本补上两件事：

  1) 校准：人类窗口自身的逐轴通过率、联合通过率、均|z| 分布。
     —— 若人类窗口自己都只有 40% 能过，那"臂 7/7 全过"意味着
        它比 59% 的真人类更"标准"，这是把目标从"像人"偷换成"像中位数"。

  2) 新轴：段末句一族（段末句/段均长、段末句长度 CV、段末句主语重复率、
     段末<10 字占比）。理由是现役 15 根轴全是均值/比值，只有 句长CV 一根
     测离散度，而人类文本的区别性恰恰在离散度上。

  与旧脚本的差异（刻意改掉的三个 bug）：
    · 人类窗口改为**全文均匀、互不重叠**（旧代码 step=400 而窗宽 1000，
      docstring 写"不重叠"但实际重叠 60%，且只覆盖语料开头约 4.5%）；
    · 引号同时认 “” 与 「」，并统计**对话覆盖率**（旧代码只认 “”，
      样本用 「」 时 quote_pct 恒为 0，成为一根永远通过的死轴）；
    · 句子层面统计先剔首尾残句（1000 字硬切会造出假短句）。

用法：
    python code/gate_calibration.py                 # 只打印人类带与校准
    python code/gate_calibration.py <样本.md> ...   # 再给这些样本打分

只读，不写盘。
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"

WIN = 1000          # 窗口宽度
N_WIN = 200         # 目标窗口数
MIN_CJK = 0.82      # 窗口内 CJK 占比下限

SENT = re.compile(r"(?<=[。！？])")
CLAUSE = re.compile(r"[^，。！？；：]+")           # 逗号级分句
QUOTE = re.compile(r"[“「]([^”」]{1,2000})[”」]")   # 两种引号都认
SIM = re.compile(r"像|仿佛|宛如|如同|似的|犹如|恍如|好似")
PRON_START = re.compile(r"^(他|她|它|老人|那人|这人|他们|她们|我|你)")
CJK = re.compile(r"[\u4e00-\u9fa5]")


def clean_len(s: str) -> int:
    """去掉标点与空白后的汉字数。"""
    return len(re.sub(r"[^\u4e00-\u9fa5]", "", s))


def axes(text: str) -> dict[str, float] | None:
    """一根文本 → 各轴数值。段级轴用全文段落，句级轴剔首尾残句。"""
    t = re.sub(r"\s", "", text)
    if not CJK.search(t):
        return None
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text)
             if clean_len(p) >= 10]
    sents = [s for s in SENT.split(t) if s]
    if len(paras) < 2 or len(sents) < 5:
        return None

    body = sents[1:-1]                       # 剔首尾残句（硬切产物）
    L = [clean_len(s) for s in sents]
    n = len(t)

    # 段末句一族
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

    # 对话
    quotes = QUOTE.findall(t)
    quote_chars = sum(clean_len(q) for q in quotes)
    q_sents = []
    for q in quotes:
        q_sents.extend([x for x in SENT.split(q) if x])
    q_lens = [clean_len(x) for x in q_sents] or [0]

    # 三连短分句：同一句内连续 ≥3 个 ≤8 字分句（动作排比）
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
        # —— 新轴：段末句一族 ——
        "para_end_ratio": last_mean / max(st.mean(para_lens), 1e-9),
        "para_end_cv": st.pstdev(last_lens) / max(last_mean, 1e-9),
        "para_end_pron%": 100 * sum(last_pron) / len(last_pron),
        "para_end_short10%": 100 * sum(1 for x in last_lens if x < 10) / len(last_lens),
    }


def human_windows(n_want: int = N_WIN) -> list[dict[str, float]]:
    """全文均匀、互不重叠地取窗口（与旧代码的 step=400 重叠取样相反）。"""
    raw = CORPUS.read_text(encoding="utf-8", errors="replace")
    step = max(WIN, (len(raw) - WIN) // (n_want * 2))   # 预算 2 倍步长，容许被过滤
    out, i = [], 0
    while len(out) < n_want and i < len(raw) - WIN:
        chunk = raw[i:i + WIN]
        i += step
        if len(CJK.findall(chunk)) < MIN_CJK * WIN:
            continue
        if chunk.count("\n") < 3:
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


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    H = human_windows()
    if len(H) < 100:
        print(f"!! 只抽到 {len(H)} 个窗口，样本不足")
        return 1
    keys = list(H[0])
    band = {k: (pct([h[k] for h in H], .1), pct([h[k] for h in H], .5),
                pct([h[k] for h in H], .9)) for k in keys}
    sig = {k: (st.pstdev([h[k] for h in H]) or 1e-9) for k in keys}

    print(f"人类基线（本脚本口径）：{len(H)} 个 {WIN} 字窗口，全文均匀、互不重叠\n")
    print(f"{'轴':<18}{'P10':>8}{'中位':>8}{'P90':>8}{'σ':>7}{'人类自身通过%':>13}")
    for k in keys:
        lo, md, hi = band[k]
        inb = 100 * sum(1 for h in H if lo <= h[k] <= hi) / len(H)
        print(f"{k:<18}{lo:>8.2f}{md:>8.2f}{hi:>8.2f}{sig[k]:>7.2f}{inb:>12.1f}%")

    # 校准：人类窗口自己能不能过闸
    print("\n=== 校准：拿人类自己的窗口去过闸门 ===")
    for k_n in (6, 7, len(keys)):
        passed = sum(1 for h in H if all(band[a][0] <= h[a] <= band[a][2] for a in keys[:k_n]))
        print(f"  「{k_n} 轴全过」的人窗口比例 = {100 * passed / len(H):5.1f}%"
              f"  （若各轴独立应为 {100 * 0.8 ** k_n:5.1f}%）")
    mz = [st.mean(abs((h[a] - band[a][1]) / sig[a]) for a in keys) for h in H]
    for thr in (0.60, 0.65, 0.80, 1.00):
        ok = 100 * sum(1 for x in mz if x <= thr) / len(mz)
        print(f"  均|z| ≤ {thr:.2f} 的人窗口比例 = {ok:5.1f}%")
    print(f"  人窗口 均|z| 分布：P5 {pct(mz, .05):.2f}  P25 {pct(mz, .25):.2f} "
          f" 中位 {pct(mz, .5):.2f}  P75 {pct(mz, .75):.2f}")

    # 给样本打分
    for arg in sys.argv[1:]:
        p = Path(arg)
        if not p.is_absolute():
            p = ROOT / arg
        if not p.exists():
            print(f"\n!! 找不到 {p}")
            continue
        a = axes(p.read_text(encoding="utf-8", errors="replace"))
        if not a:
            print(f"\n!! {p.name} 样本过短或分段不足，无法打分")
            continue
        print(f"\n=== {p.name} ===")
        print(f"{'轴':<18}{'值':>9}{'百分位':>9}{'带内':>7}")
        for k in keys:
            lo, md, hi = band[k]
            pctl = 100 * sum(1 for h in H if h[k] <= a[k]) / len(H)
            print(f"{k:<18}{a[k]:>9.2f}{pctl:>8.1f}%{'  ✓' if lo <= a[k] <= hi else '  ✗'}")
        ok = sum(1 for k in keys if band[k][0] <= a[k] <= band[k][2])
        amz = st.mean(abs((a[k] - band[k][1]) / sig[k]) for k in keys)
        print(f"过审 {ok}/{len(keys)}   均|z| {amz:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
