# -*- coding: utf-8 -*-
"""句长的统一口径 —— 只在这里实现一次。

为什么要单独建一个模块：这个项目已经因为「同一个概念有两套实现」翻车过。
`narrative_dims.SIMILE` 漏了单字「像」，导致「明喻恒为零」这个错误结论
存活了好几轮。句长现在同时被 code/next_step_probe.py 与 code/eval_next.py 用，
若各写一份，迟早漂移。统一从这里 import。

两个口径，必须分清：
  all_sent    所有句子（含引号内的对白）
  narr_sent   去掉引号内对白之后的句子

作者实测（1342 个 700–1300 字窗口）：
  全部句子      均值 30.64  中位 28.07
  去对白后      均值 35.16  中位 34.33
  对白占比 vs 句长  相关 r = -0.641

按对白占比分带（中位）：
  对白 0–10%    all 42.67   narr 43.08
  对白 10–30%   all 34.44   narr 38.79
  对白 30–50%   all 26.40   narr 33.43
  对白 50–70%   all 23.39   narr 29.90
  对白 70%+     all 20.88   narr 26.91

所以「我们的句长比作者短」这个判断，必须在对白占比可比的条件下做，
否则会把「场景对白多」误读成「句子短」。但排掉混淆之后差距仍在：
reg5c 对白 21.5%、all 18.63 / narr 18.60，而作者同带为 34.44 / 38.79。
"""
import math
import re

QUOTE = re.compile(r"“[^”]*”|「[^」]*」")

# 作者按对白占比分带的参照（中位），供「同带比较」使用
BY_DIALOGUE = [
    (0, 10, 42.67, 43.08),
    (10, 30, 34.44, 38.79),
    (30, 50, 26.40, 33.43),
    (50, 70, 23.39, 29.90),
    (70, 101, 20.88, 26.91),
]
# 「连续的字定语」按对白占比分带的参照（中位/均值口径为窗口均值）
# 来源 same probe：0-10% 6.31 / 10-30% 5.61 / 30-50% 5.24 / 50-70% 4.69 / 70%+ 4.10
DE_RUN_BY_DIALOGUE = [
    (0, 10, 6.31),
    (10, 30, 5.61),
    (30, 50, 5.24),
    (50, 70, 4.69),
    (70, 101, 4.10),
]
AUTHOR_ALL = {"mean": 30.64, "median": 28.07}
AUTHOR_NARR = {"mean": 35.16, "median": 34.33}


def narr_text(t: str) -> str:
    return QUOTE.sub("", t)


def sent_stats(t: str) -> dict:
    """一次给出两个口径的句长，以及该走哪个参照带。"""
    from metrics import n_chars, sentences
    from narrative_dims import narr_dims

    all_ss = [s for s in sentences(t) if n_chars(s) > 0]
    nar_ss = [s for s in sentences(narr_text(t)) if n_chars(s) > 0]
    a = (sum(n_chars(s) for s in all_ss) / len(all_ss)) if all_ss else float("nan")
    b = (sum(n_chars(s) for s in nar_ss) / len(nar_ss)) if nar_ss else float("nan")
    d = narr_dims(t)["dialogue_line_share"]
    ref = next((row for row in BY_DIALOGUE if row[0] <= d < row[1]), BY_DIALOGUE[-1])
    from repetition_probe import profile
    dr = next((row for row in DE_RUN_BY_DIALOGUE if row[0] <= d < row[1]),
              DE_RUN_BY_DIALOGUE[-1])
    return {"sent_all": a, "sent_narr": b, "dialogue": d,
            "band": f"{ref[0]}-{ref[1]}%", "band_all": ref[2], "band_narr": ref[3],
            "band_de_run": dr[2], "de_run": profile(t)["de_run"]}


def verdict(stats: dict, tol: float = 0.15) -> dict:
    """同带比较：是否落在作者该带的 ±tol 内（默认 ±15%）。"""
    out = {}
    for key, ref_key in (("sent_all", "band_all"), ("sent_narr", "band_narr")):
        v, r = stats[key], stats[ref_key]
        ok = not math.isnan(v) and abs(v - r) <= r * tol
        out[key] = {"value": round(v, 2) if not math.isnan(v) else None,
                    "ref": r, "in_band": ok,
                    "ratio": round(v / r, 3) if (r and not math.isnan(v)) else None}
    return out
