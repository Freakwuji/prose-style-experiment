# -*- coding: utf-8 -*-
"""指标筛：哪些风格量在 1300 字上"测得准"且"能分开人机"。

动机（plans/197 / plans/201 §五-3）：
  b4_char 在 1300 字上折半信度只有 .362，单篇调不准，所以继续在它上面调参是在噪声里雕刻。
  本项目要往下走，**必须先找出一个在 1300 字上信度足够高、同时还能分开人机的量**。

本脚本对每个候选指标算两件事：
  1. **折半信度**：把每篇按句边界对半切，两半各算一次，求 r(前半,后半)，
     再 Spearman-Brown 校正到全篇长度 → R；
  2. **区分力**：人类 42 篇 vs 机器 42 篇的**精确 AUC**（Mann-Whitney，不依赖正态）。

筛选线（写死）：
  R ≥ .70 且 AUC ≥ .65  → **可用**（既稳又分得开）
  R ≥ .70 且 AUC < .65  → 稳但分不开（可作为"没被污染"的对照量）
  R < .70               → 不稳（1300 字上不可作为控制目标）

长度依赖的指标（TTR 一类）标注 `len-dep`：它们随文本长度系统变化，
**Spearman-Brown 外推对它们无效**，只报半篇 r。

用法：
  python -X utf8 code/metric_screen.py
  python -X utf8 code/metric_screen.py --json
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

import _gen_v6_c2_check as g                      # noqa: E402
from b4_char import b4_char, pearson               # noqa: E402
from clause_density import per_text                # noqa: E402
from metrics_v2 import STOP, b4, hz, sents         # noqa: E402

R = ROOT / "results"
CJK = re.compile(r"[\u4e00-\u9fff]")


def _bigrams(t: str) -> list[str]:
    ss = sents(t)
    out: list[str] = []
    for s in ss:
        for i in range(len(s) - 1):
            bg = s[i:i + 2]
            if len(CJK.findall(bg)) == 2 and bg not in STOP:
                out.append(bg)
    return out


def _hapax(t: str) -> float:
    bg = _bigrams(t)
    if not bg:
        return 0.0
    cnt: dict[str, int] = {}
    for x in bg:
        cnt[x] = cnt.get(x, 0) + 1
    return sum(1 for v in cnt.values() if v == 1) / len(cnt)


def _ttr(t: str) -> float:
    bg = _bigrams(t)
    return (len(set(bg)) / len(bg)) if bg else 0.0


def _pctl(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    xs = sorted(xs)
    k = (len(xs) - 1) * q
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return xs[lo] if lo == hi else xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


# name, fn(text)->float, 是否长度依赖
METRICS = [
    ("sent_mean", lambda t: st.mean([hz(s) for s in sents(t)]) if sents(t) else 0.0, False),
    ("sent_p90", lambda t: _pctl([hz(s) for s in sents(t)], 0.90), False),
    ("sent_sd", lambda t: st.pstdev([hz(s) for s in sents(t)]) if len(sents(t)) > 1 else 0.0, False),
    # R344 途中定：人机差别主要不在句长"位置"，在"离散度"——
    # 人类 CV 0.652（p10 7.6 / p90 46.1），q 臂均长 27.3 却 CV 只有 0.233。
    ("sent_cv", lambda t: (st.pstdev([hz(s) for s in sents(t)]) /
                           st.mean([hz(s) for s in sents(t)]))
     if len(sents(t)) > 1 and st.mean([hz(s) for s in sents(t)]) else 0.0, False),
    ("short15_share", lambda t: (sum(1 for s in sents(t) if hz(s) <= 15) /
                                 len(sents(t))) if sents(t) else 0.0, False),
    ("long40_share", lambda t: (sum(1 for s in sents(t) if hz(s) >= 40) /
                                len(sents(t))) if sents(t) else 0.0, False),
    ("clause_per_1000", lambda t: per_text(t)["clause_per_1000"], False),
    ("clause_per_sent", lambda t: per_text(t)["clause_per_sent"], False),
    ("link_per_1000", lambda t: per_text(t)["link_per_1000"], False),
    ("fw_per_clause", lambda t: g.fn_report("x", t)["fw_per_clause"], False),
    ("punct_dens", lambda t: g.fn_report("x", t)["punct_dens"], False),
    ("dial", lambda t: g.fn_report("x", t)["dial"], False),
    ("quote_per1k", lambda t: g.fn_report("x", t)["quote_per1k"], False),
    ("long45_55_share", lambda t: g.fn_report("x", t)["long45_55_share"], False),
    ("b4", lambda t: b4(t)["mean_gap"], False),
    ("b4_char", lambda t: b4_char(t)["mean_gap_char"], False),
    ("hapax_share", _hapax, True),
    ("bigram_ttr", _ttr, True),
]


def halves(t: str):
    ss = sents(t)
    if len(ss) < 8:
        return None
    tot = sum(hz(s) for s in ss)
    if tot < 400:
        return None
    acc, cut = 0, 0
    for i, s in enumerate(ss[:-1]):
        acc += hz(s)
        if acc >= tot / 2:
            cut = i + 1
            break
    if cut < 3 or len(ss) - cut < 3:
        return None
    a, b = "".join(ss[:cut]), "".join(ss[cut:])
    if hz(a) < 150 or hz(b) < 150:
        return None
    return a, b


def exact_auc(pos: list[float], neg: list[float]) -> float:
    win = tot = 0
    for x in pos:
        for y in neg:
            win += 1 if x > y else (0.5 if x == y else 0)
            tot += 1
    return win / tot if tot else 0.5


def main() -> int:
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    human = [d["text"] for d in corp["human"]]
    machine = [d["text"] for d in corp["machine"]]

    rows = []
    for name, fn, lendep in METRICS:
        xs, ys, hf, mf = [], [], [], []
        for texts, acc in ((human, hf), (machine, mf)):
            for t in texts:
                h = halves(t)
                if not h:
                    continue
                try:
                    xs.append(fn(h[0]) if texts is human else None)
                    ys.append(fn(h[1]) if texts is human else None)
                    acc.append(fn(t))
                except Exception:
                    pass
        # 重做一遍，把两组的半篇值合成整体求 r（人+机合并，增大方差）
        xs, ys = [], []
        for texts in (human, machine):
            for t in texts:
                h = halves(t)
                if not h:
                    continue
                try:
                    xs.append(fn(h[0]))
                    ys.append(fn(h[1]))
                except Exception:
                    pass
        try:
            a = [fn(t) for t in human]
            b = [fn(t) for t in machine]
        except Exception as e:
            print("跳过 %s：%s" % (name, e))
            continue
        rh = pearson(xs, ys)
        sb = 2 * rh / (1 + rh) if rh > -1 else 0.0
        auc = exact_auc(b, a)
        sd_all = st.stdev(a + b)
        gap = st.mean(b) - st.mean(a)
        rows.append({"metric": name, "r_half": rh, "R": sb,
                     "auc": auc, "human": st.mean(a), "machine": st.mean(b),
                     "gap": gap, "sd": sd_all, "len_dep": lendep,
                     "d_prime": gap / sd_all if sd_all else 0.0,
                     "n_halves": len(xs)})

    for r in rows:
        r["disc"] = max(r["auc"], 1.0 - r["auc"])
    rows.sort(key=lambda r: (-r["disc"], -r["R"]))
    print("\n%-18s %7s %7s %7s %9s %9s %8s %6s  %s"
          % ("指标", "r_半篇", "R_全篇", "判别力", "人类", "机器", "差", "d'", "判定"))
    for r in rows:
        if r["R"] >= 0.70 and r["disc"] >= 0.65:
            mark = "**可用**"
        elif r["R"] >= 0.70:
            mark = "稳/分不开"
        else:
            mark = "不稳"
        if r["len_dep"]:
            mark += " len-dep"
        print("%-18s %7.3f %7.3f %7.3f %9.3f %9.3f %+8.3f %6.2f  %s"
              % (r["metric"], r["r_half"], r["R"], r["disc"], r["human"],
                 r["machine"], r["gap"], r["d_prime"], mark))

    ok = [r for r in rows if r["R"] >= 0.70 and r["disc"] >= 0.65]
    print("\n===== 可用（R ≥ .70 且 AUC ≥ .65）=====")
    if ok:
        for r in ok:
            print("   %-18s R=%.3f  判别力=%.3f  人 %.3f vs 机 %.3f"
                  % (r["metric"], r["R"], r["disc"], r["human"], r["machine"]))
    else:
        print("   **一个都没有。**")

    print("\n===== 参照 =====")
    bc = next(r for r in rows if r["metric"] == "b4_char")
    print("   b4_char：R=%.3f（%s），AUC=%.3f ⇒ 这正是 plans/197 的结论"
          % (bc["R"], "不稳" if bc["R"] < 0.70 else "稳", bc["auc"]))
    print("   注：R ≥ .70 但 AUC < .65 的量可作为'没被人机差异污染'的对照量；")
    print("       len-dep 指标（TTR/hapax）随长度系统变化，R 只能按半篇读，不能 SB 外推。")

    if "--json" in sys.argv:
        p = R / "metric_screen.json"
        p.write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                     encoding="utf-8", newline="")
        print("\n→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
