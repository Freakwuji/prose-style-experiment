# -*- coding: utf-8 -*-
"""L 带校准 + KS 判据 + 1c 自检（按 plans/00-goal.md §V3.2 口径重写）。

## 为什么改名
本脚本原先自称在算「人类基线」。按 §V3.1(2)，这个说法是错的：
200 个窗口全部来自刘慈欣一人，它只是 **L 带（目标作者带）**，不是
**H 带（人类普遍带，多作者同体裁）**。混用会犯两类错：
  · 用 L 带评「像人」 → 把一位作者的用词习惯当人类共性
    （例：`得+像` 的 P90=0 是他从不用这种句式，不是人类不用）；
  · 用 H 带评「像刘慈欣」 → 惩罚作者本人的离散度（他过 H 带七轴只有 43%）。
H 带**尚未构建**，是 §V3.3 M-A 的待办（需 ≥2 位风格较远的中文科幻作者）。

## 判据口径（§V3.2 1b / 1c）
  · 通过线 = **KS 检验 p>0.05** 且臂中位落在作者 **P25–P75**；
  · **不得**再用「五轴全落 P10–P90」当通过线——那会让通过线严于作者本人
    （作者按定义只有 80% 过单轴），重演 §1.5 那个错误。本脚本仍打印 P10–P90，
    但只作**诊断**，标签写明「不得作通过线」；
  · 每臂 **≥5 样本**，n<5 一律记「未检出」，不得声称通过；
  · **1c 自检**：作者自己的窗口做同样检验，不拒绝率应 ≈95%；
    低于 90% 说明检验实现或窗口口径有误，**判据作废**，不得使用。

## 已知功效限制（必须随结论一起报）
n=5 的臂对 200 个作者窗口做 KS，**功效极低**：p>0.05 只说明「未检出差异」，
**不说明分布相同**。要证「相同」需 TOST 或 n≥48（§V3.2 判据 2 已用配对设计绕开这个问题）。

用法：
    python code/gate_calibration.py                  # L 带 + 1c 自检
    python code/gate_calibration.py a.md b.md ...     # 再给样本打分；≥5 个时跑 KS
只读，不写盘。
"""
from __future__ import annotations

import math
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"

BAND = "L 带（目标作者：刘慈欣）"
WIN = 1000
N_WIN = 200
MIN_CJK = 0.82

SENT = re.compile(r"(?<=[。！？])")
CLAUSE = re.compile(r"[^，。！？；：]+")
QUOTE = re.compile(r"[“「]([^”」]{1,2000})[”」]")
SIM = re.compile(r"像|仿佛|宛如|如同|似的|犹如|恍如|好似")
PRON_START = re.compile(r"^(他|她|它|老人|那人|这人|他们|她们|我|你)")
CJK = re.compile(r"[\u4e00-\u9fa5]")


def clean_len(s: str) -> int:
    return len(re.sub(r"[^\u4e00-\u9fa5]", "", s))


def axes(text: str) -> dict[str, float] | None:
    """一根文本 → 各轴数值。段级轴用全文段落，句级轴剔首尾残句。"""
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


DISPERSION_AXES = ["sent_cv", "para_end_ratio", "para_end_cv",
                   "para_end_pron%", "para_end_short10%"]


def author_windows(n_want: int = N_WIN) -> list[dict[str, float]]:
    """全文均匀、互不重叠地取 L 带窗口（与旧 step=400 的 60% 重叠相反）。"""
    raw = CORPUS.read_text(encoding="utf-8", errors="replace")
    step = max(WIN, (len(raw) - WIN) // (n_want * 2))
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


def ks_2samp(a: list[float], b: list[float]) -> tuple[float, float]:
    """两样本 KS：返回 (D, 渐近 p)。不需要 scipy。

    **结值（ties）必须一次推进两侧**：像 para_end_pron% 这种 56% 都取 0 的轴，
    若在相等值时只推进一侧，CDF 差会被算成 0.56（实测会把同分布判成 100% 拒绝）。
    这是本项目 1c 自检第一次运行就抓到的实现错误。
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
    """置换检验 p 值：对离散/重结值轴比渐近公式可靠（渐近 KS 假设连续分布）。"""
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


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    Lw = author_windows()
    if len(Lw) < 100:
        print(f"!! 只抽到 {len(Lw)} 个 L 带窗口，样本不足")
        return 1
    keys = list(Lw[0])
    band = {k: (pct([h[k] for h in Lw], .1), pct([h[k] for h in Lw], .5),
                pct([h[k] for h in Lw], .9), pct([h[k] for h in Lw], .25),
                pct([h[k] for h in Lw], .75)) for k in keys}
    sig = {k: (st.pstdev([h[k] for h in Lw]) or 1e-9) for k in keys}

    print(f"{BAND}：{len(Lw)} 个 {WIN} 字窗口，全文均匀、互不重叠")
    print("⚠ H 带（多作者人类普遍带）**尚未构建** —— 本表不可用于判断「像不像人写的」。\n")
    print(f"{'轴':<20}{'P10':>8}{'中位':>8}{'P90':>8}{'P25':>8}{'P75':>8}{'σ':>7}")
    for k in keys:
        lo, md, hi, p25, p75 = band[k]
        print(f"{k:<20}{lo:>8.2f}{md:>8.2f}{hi:>8.2f}{p25:>8.2f}{p75:>8.2f}{sig[k]:>7.2f}")
    print("\n（P10–P90 仅作诊断，**不得作通过线**，见 §V3.2 1b）")

    # ---- 1c 自检：L 带窗口反复随机拆半，看拒绝率是否 ≈5% ----
    print(f"\n=== 1c 自检（L 带窗口随机拆半 ×20 次，KS 置换 p）===")
    import random
    K = 20
    total_rej = 0
    for k in DISPERSION_AXES:
        vals = [h[k] for h in Lw]
        rej = 0
        for s in range(K):
            idx = list(range(len(vals)))
            random.Random(1000 + s).shuffle(idx)
            h1 = [vals[i] for i in idx[: len(vals) // 2]]
            h2 = [vals[i] for i in idx[len(vals) // 2:]]
            if ks_perm_p(h1, h2, n_perm=400, seed=s) <= 0.05:
                rej += 1
        total_rej += rej
        rate = 100 * rej / K
        flag = "OK" if rate <= 10 else "偏高"
        print(f"  {k:<20} 拒绝率 {rej:>2}/{K} = {rate:>4.0f}%   {flag}")
    overall_rej = 100 * total_rej / (K * len(DISPERSION_AXES))
    print(f"  1c 自检总拒绝率 = {overall_rej:.0f}%（应 ≈5%，上限 10%）")
    if overall_rej > 10:
        print("  !! 1c 未过：先查窗口/分段口径或检验实现，**判据作废不得使用**（§V3.2 1c）")
    else:
        print("  1c 通过：检验实现与窗口口径可用。")

    # ---- 旧式联合通过率：只作诊断 ----
    print("\n=== 诊断：作者窗口过 P10–P90 的比例（**不得作通过线**）===")
    for k_n in (6, 7, len(keys)):
        passed = sum(1 for h in Lw if all(band[a][0] <= h[a] <= band[a][2] for a in keys[:k_n]))
        print(f"  「{k_n} 轴全过」= {100 * passed / len(Lw):5.1f}%"
              f"（若各轴独立应为 {100 * 0.8 ** k_n:5.1f}%）")

    # ---- 样本打分 ----
    samples: dict[str, dict[str, float]] = {}
    for arg in sys.argv[1:]:
        p = Path(arg)
        if not p.is_absolute():
            p = ROOT / arg
        if not p.exists():
            print(f"\n!! 找不到 {p}")
            continue
        a = axes(p.read_text(encoding="utf-8-sig", errors="replace"))
        if not a:
            print(f"\n!! {p.name} 样本过短或分段不足，无法打分")
            continue
        samples[p.name] = a
        print(f"\n=== {p.name} ===")
        print(f"{'轴':<20}{'值':>9}{'L带百分位':>11}{'P10–P90':>10}")
        for k in keys:
            lo, md, hi, p25, p75 = band[k]
            pctl = 100 * sum(1 for h in Lw if h[k] <= a[k]) / len(Lw)
            inside = "在带内" if lo <= a[k] <= hi else "出带"
            print(f"{k:<20}{a[k]:>9.2f}{pctl:>10.1f}%{inside:>10}")

    # ---- KS 判据（≥5 样本才算，§V3.2 1b） ----
    if 1 <= len(samples) < 5:
        print(f"\n!! 只有 {len(samples)} 个样本 < 5：按 §V3.2 1b 记「未检出」，不得声称通过。")
    elif len(samples) >= 5:
        print(f"\n=== 判据 1b：五根离散度轴 vs L 带（KS + 置换 p，n={len(samples)}）===")
        print(f"{'轴':<20}{'臂中位':>9}{'中位百分位':>11}{'KS D':>8}{'p置换':>8}{'判定':>8}")
        all_pass = True
        for k in DISPERSION_AXES:
            vals = [s[k] for s in samples.values()]
            ref = [h[k] for h in Lw]
            d, _ = ks_2samp(vals, ref)
            p = ks_perm_p(vals, ref, n_perm=2000, seed=7)
            med = st.median(vals)
            med_pctl = 100 * sum(1 for h in Lw if h[k] <= med) / len(Lw)
            lo25, hi75 = band[k][3], band[k][4]
            in_mid = lo25 <= med <= hi75
            ok = (p > 0.05) and in_mid
            all_pass &= ok
            print(f"{k:<20}{med:>9.2f}{med_pctl:>10.1f}%{d:>8.3f}{p:>8.3f}"
                  f"{'通过' if ok else '未过':>8}")
        print(f"\n1b 总判定：{'通过' if all_pass else '未通过'}")
        print("注意：n=5 时 KS 功效很低，p>0.05 只说明「未检出差异」，**不说明分布相同**。")
        print("      要证「相同」需 n≥48 或 TOST；要证「更好」用 §V3.2 判据 2B 的配对设计。")

    return 0


if __name__ == "__main__":
    sys.exit(main())
