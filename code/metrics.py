#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""统一指标口径（与 novel-style-diff.mjs / novel-ai-tell-lint.mjs 对齐）。

所有下游脚本（anchors / stats / 报告生成）都必须从这里取指标，
文档里出现的数字只允许来自 results.json —— 禁止手抄。

三种基线口径：
  baseline()               逐章（n=8），σ 为章间总体标准差（距离用）
  window_baseline()        等长窗口（700–1300 字，按段落累积），消除长度混淆
  dialogue_dense_baseline() 只取引号密度 ≥15/千字的窗口，作为"作者写对白密集段落"的对照
"""
import json
import re
import sys
from pathlib import Path

BOOK_DIR = Path(r"D:\My World\Fictions\无机神皇\novels\无机神皇")

AI_WORDS = [
    "首先", "其次", "最后", "总之", "总的来说", "综上所述", "由此可见", "不难看出",
    "值得注意的是", "值得一提的是", "与此同时", "此外", "更重要的是", "换言之",
    "深刻地", "至关重要", "不可或缺", "举足轻重", "不仅仅是", "更是", "不再是",
    "仿佛", "宛如", "如同一幅", "无声地", "不由自主", "不禁", "不由得",
    "空气凝固", "死一般的寂静", "五味杂陈", "不寒而栗", "心头一紧", "瞳孔一缩",
    "嘴角勾起", "微微一笑", "深吸一口气", "沉声道", "淡淡道",
]

ACTION_WORDS = [
    "一剑", "剑光", "飞剑", "劈", "斩", "刺", "击", "轰", "炸", "撞", "撞开", "退", "闪身",
    "一拳", "掌", "力道", "攻势", "交手", "对手", "敌人", "血", "杀", "崩", "碎裂", "冲",
]

# 「不是…是」：第一版要求"是"紧跟分隔符，漏掉规范形「不是A，而是B」（作者正文有 1 处）；
# 第二版加 (?:而)? 分支，见 docs/review2.md N6。
NEG_ASSERT = re.compile(r"不是[^。！？\n]{1,25}(?:[，,、；]|——)\s*(?:而)?是")

# 段末总结句：第一版只认 6 个短语，漏掉"没出声/没吭声"一类（24 份样本里有 7 段）；
# 第二版扩词表，仍要求落在段末。见 docs/review2.md N6。
ENDING_SUMMARY = re.compile(
    r"(没有说话|没再说话|没出声|没有出声|没吭声|没言语|一句话也没说|没再开口|"
    r"沉默(了|着|下来)?|不再开口|默然|陷入沉默)[。”」』…]?$"
)

SENT_SPLIT = re.compile(r"(?<=[。！？…])")
PARA_SPLIT = re.compile(r"\r?\n+")


def strip_marks(text: str) -> str:
    """去掉 markdown 标题行（与 .mjs 的 stripHash 一致）。"""
    return "\n".join(
        ln for ln in text.replace("\r\n", "\n").split("\n") if not ln.lstrip().startswith("#")
    )


def n_chars(s: str) -> int:
    return len(re.sub(r"\s", "", s))


def paragraphs(text: str):
    return [p.strip() for p in PARA_SPLIT.split(strip_marks(text)) if p.strip()]


def sentences(text: str):
    out = []
    for p in paragraphs(text):
        for s in SENT_SPLIT.split(p):
            s = s.strip()
            if n_chars(s) > 0:
                out.append(s)
    return out


def per1k(n: float, total_chars: int) -> float:
    return round(1000.0 * n / max(1, total_chars), 3)


def _sd(xs):
    """总体标准差（除以 n）。距离用的 σ 统一走这里，文档里必须写明。"""
    if len(xs) < 2:
        return 0.0
    m = sum(xs) / len(xs)
    return (sum((x - m) ** 2 for x in xs) / len(xs)) ** 0.5


def metrics(text: str) -> dict:
    """返回一份文本的全部指标。dash / quote / dunhao 均为每千字密度。"""
    t = strip_marks(text)
    C = n_chars(t)
    S = sentences(t)
    P = paragraphs(t)
    lens = [n_chars(s) for s in S]
    mean = sum(lens) / len(lens) if lens else 0.0
    sd = _sd(lens)

    def share(lo, hi):
        if not lens:
            return 0.0
        return round(100.0 * sum(1 for x in lens if lo <= x <= hi) / len(lens), 2)

    m = {
        "chars": C,
        "sentences": len(S),
        "paragraphs": len(P),
        "mean_sent_len": round(mean, 2),
        "sent_len_cv": round(sd / mean, 3) if mean else 0.0,
        "share_le12": share(1, 12),
        "share_gt35": share(36, 10 ** 6),
        "para_mean_len": round(C / len(P), 2) if P else 0.0,
        "share_short_para": round(100.0 * sum(1 for p in P if n_chars(p) <= 12) / len(P), 2) if P else 0.0,
        "dash_per1k": per1k(t.count("——"), C),
        "quote_per1k": per1k(t.count("“"), C),
        # 附加口径（2026-11-28 新增，不替换 quote_per1k）：模型的对白引号有三种写法——
        # “”、「」、ASCII "。只数“”会把后两种样本的对白密度算成 0（N1 中 18 份里 6 份如此）。
        "quote_any_per1k": per1k(sum(t.count(c) for c in "“‘「『\""), C),
        "dunhao_per1k": per1k(t.count("、"), C),
        "neg_assert": len(NEG_ASSERT.findall(t)),
        "ta_per1k": per1k(t.count("他"), C),
        "ai_word_per1k": per1k(sum(t.count(w) for w in AI_WORDS), C),
        # 契约观察项（原始计数 + 每千字密度；作者基线是整章计数，不能与 ≈1k 字样本直接比）
        "dash_clause": len(re.findall(r"——[^。！？\n]{6,}", t)),
        "single_sent_para": sum(1 for p in P if len(sentences(p)) == 1 and n_chars(p) <= 20),
        "ending_summary": sum(1 for p in P if ENDING_SUMMARY.search(p)),
        "action_per1k": per1k(sum(t.count(w) for w in ACTION_WORDS), C),
    }
    return _with_density(m)


def _with_density(m: dict) -> dict:
    """给契约观察项补每千字密度，供跨长度比较。"""
    C = max(1, m["chars"])
    for k in ("neg_assert", "dash_clause", "single_sent_para", "ending_summary"):
        m[k + "_per1k"] = per1k(m[k], C)
    return m


MAIN_METRICS = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35", "dash_per1k", "quote_per1k"]
SUB_METRICS = ["para_mean_len", "share_short_para", "dunhao_per1k", "neg_assert", "ta_per1k", "ai_word_per1k"]
CONTRACT_METRICS = ["neg_assert", "dash_clause", "single_sent_para", "ending_summary"]
# 契约项的每千字密度：作者基线是整章计数（章均 3522 字），臂内是 ≈1k 字样本，原始计数不能直接并列
CONTRACT_DENSITY = [k + "_per1k" for k in CONTRACT_METRICS]


def book_chapters() -> list:
    files = sorted(BOOK_DIR.glob("*.md"))
    return [(f.stem, f.read_text(encoding="utf-8")) for f in files]


def _agg(rows, n_key=None):
    out = {"chapters": rows, "mu": {}, "sigma": {}}
    if n_key:
        out[n_key] = len(rows)
    for k in MAIN_METRICS + SUB_METRICS + CONTRACT_METRICS + CONTRACT_DENSITY:
        xs = [r[k] for r in rows if k in r]
        if not xs:
            continue
        out["mu"][k] = round(sum(xs) / len(xs), 3)
        out["sigma"][k] = round(_sd(xs), 3)
    return out


def baseline() -> dict:
    rows = []
    for name, txt in book_chapters():
        m = metrics(txt)
        m["chapter"] = name
        rows.append(m)
    return _agg(rows)


def window_baseline(lo: int = 700, hi: int = 1300, quote_min: float = 0.0,
                    action_min: float = 0.0) -> dict:
    """等长窗口：按段落累积切窗口。

    quote_min > 0 → 只保留引号密度达标的窗口（对白密集口径，用于对话场景）；
    action_min > 0 → 只保留动作词密度达标的窗口（动作密集口径，用于战斗场景）。
    两者互斥使用，均由调用方指定；阈值是看到 34 个窗口分布之后定的（见报告 §3.1）。
    """
    rows = []
    for name, txt in book_chapters():
        buf = ""
        for p in paragraphs(txt):
            buf = (buf + "\n" + p) if buf else p
            if n_chars(buf) >= lo:
                if n_chars(buf) <= hi:
                    m = metrics(buf)
                    ok = (quote_min <= 0 or m["quote_per1k"] >= quote_min) and \
                         (action_min <= 0 or m["action_per1k"] >= action_min)
                    if ok:
                        m["chapter"] = name
                        rows.append(m)
                buf = ""
    return _agg(rows, n_key="n_windows")


def dialogue_dense_baseline() -> dict:
    """作者写对白密集段落时的基线（引号密度 ≥8/千字的窗口，约前四分之一）。

    说明：作者 34 个等长窗口的引号密度中位数 4.19、最大值 14.32；
    门槛取 8 而不是 15，是因为 15 在作者全部窗口中不存在（最高 14.32）。
    该口径只用于对话场景；战斗场景用 action_dense_baseline()。
    """
    return window_baseline(quote_min=8.0)


def action_dense_baseline() -> dict:
    """作者写动作密集段落时的基线（动作词密度 ≥6/千字的等长窗口，n≈9）。

    与对白密集口径对称：战斗场景不能拿对话基线打分，否则会出现
    "用对白密度当尺子量打斗"的错配（docs/review2.md N1 的根源）。
    阈值 6 的依据：34 个窗口的动作词密度中位数约 4.0、上四分位 6.9、最高 14.27，
    取 6 得到 9 个窗口（与对白口径的 7 个量级相当）；仍是事后选定，见报告 §3.1。
    注意：动作词表只有 26 个词，是粗代理，不是"打斗强度"的度量。
    """
    return window_baseline(action_min=6.0)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--all":
        print(json.dumps({"chapters": baseline()["mu"], "windows": window_baseline()["mu"],
                          "dialogue_dense": dialogue_dense_baseline()["mu"]}, ensure_ascii=False, indent=2))
    elif len(sys.argv) > 1 and sys.argv[1] == "--dialogue":
        b = dialogue_dense_baseline()
        print(json.dumps({"n": b["n_windows"], "mu": b["mu"], "sigma": b["sigma"]}, ensure_ascii=False, indent=2))
    elif len(sys.argv) > 1:
        print(json.dumps(metrics(Path(sys.argv[1]).read_text(encoding="utf-8")), ensure_ascii=False, indent=2))
    else:
        print(json.dumps({"mu": baseline()["mu"], "sigma": baseline()["sigma"]}, ensure_ascii=False, indent=2))


