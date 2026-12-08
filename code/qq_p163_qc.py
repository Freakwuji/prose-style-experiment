"""P163 操纵有效性检验：孤立比喻臂真的"套话化"了吗？

## 为什么必须有这个文件

P163 的全部推理建立在"两臂比喻**数量相同**、只有**性质**不同"这一条上。若只凭"指令照做了"，
那么 Δacc 一旦显著，就说不清是比喻性质造成的还是改写副作用造成的。
（本研究已踩过五次"把未验证的前提当结论用"，故此处必须先量化。）

## 关键教训：两次测错构念（留档）

| 指标 | 预期 | 实测 | 为什么错 |
|---|---|---|---|
| 喻体 vs 本篇其余句子的二元组覆盖率 | orphan 更低 | **orphan 更高 +0.062** | 通用套话由高频词构成，与任何中文文本重合都更高。测的是"词汇常见度"，不是"语境支撑" |
| 语料内 `idf`（喻体词在全 120 篇里多罕见） | orphan 更低 | **orphan 更高 +1.86** | 套话词（"一场梦""一层雾"）在科幻语料里**根本不出现** ⇒ `df=0` ⇒ 被算成"最罕见" |

⇒ 小语料内做不了"罕见度"。改用与**套话**真正同构的性质：

## 采用的指标：**跨篇重复度**

> 套话的特征不是"罕见"，而是**在各篇之间反复复用**；具体意象则是**每篇独有**。

- 对每处喻体片段，取其汉字二元组在**本臂全部 120 篇**中的平均文档频率
- 预期：**orphan ≫ simlen**
- **控制**：同样统计**整篇文本**（非喻体）的臂内重复度。若两臂整体重复度相当，
  则喻体上的差异是"套话化"特有的，不是两臂整体文风差异

用法：
    python -X utf8 code/qq_p163_qc.py
输出：results/qq_p163_qc.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent

SRC = ROOT / "results" / "qq_p163_orphan_texts.json"
OUT = ROOT / "results" / "qq_p163_qc.json"
TRIG = ("好像", "似的", "仿佛", "如同", "宛如", "犹如", "像")
SPLIT = "。！？；\n"
STOP = "，、,：:"


def spans(text: str, maxlen: int = 26) -> list:
    """抽出所有喻体片段：触发词之后 → 最近的句末或逗号。"""
    out = []
    for m in re.finditer("|".join(TRIG), text):
        i = m.end()
        j = i
        while j < len(text) and j - i < maxlen and text[j] not in SPLIT and text[j] not in STOP:
            j += 1
        seg = text[i:j].strip()
        if len(seg) >= 3:
            out.append((m.start(), seg))
    return out


def bigrams(s: str) -> set:
    s = re.sub(r"[^\u4e00-\u9fff]", "", s)
    return {s[k:k + 2] for k in range(len(s) - 1)}


def arm_df(texts) -> dict:
    df: dict = {}
    for t in texts:
        for g in set(bigrams(t)):
            df[g] = df.get(g, 0) + 1
    return df


def score_segments(texts, df) -> np.ndarray:
    out = []
    for t in texts:
        for _p, s in spans(t):
            g = bigrams(s)
            if g:
                out.append(float(np.mean([df.get(x, 0) for x in g])))
    return np.array(out)


def score_whole(texts, df) -> np.ndarray:
    """控制量：整篇文本（非喻体）的臂内重复度。"""
    out = []
    for t in texts:
        g = bigrams(t)
        if g:
            out.append(float(np.mean([df.get(x, 0) for x in g])))
    return np.array(out)


def main() -> int:
    tx = json.loads(SRC.read_text(encoding="utf-8"))["texts"]
    keys = sorted(tx)
    base_txt = [tx[k]["base"] for k in keys]
    orph_txt = [tx[k]["new"] for k in keys]
    dfb, dfo = arm_df(base_txt), arm_df(orph_txt)

    sb, so = score_segments(base_txt, dfb), score_segments(orph_txt, dfo)
    wb, wo = score_whole(base_txt, dfb), score_whole(orph_txt, dfo)

    # 逐篇配对：每篇喻体片段的平均重复度
    per = []
    for k in keys:
        t = tx[k]
        b = [float(np.mean([dfb.get(x, 0) for x in bigrams(s)])) for _p, s in spans(t["base"]) if bigrams(s)]
        o = [float(np.mean([dfo.get(x, 0) for x in bigrams(s)])) for _p, s in spans(t["new"]) if bigrams(s)]
        if b and o:
            per.append(float(np.mean(o)) - float(np.mean(b)))

    n_span_b = sum(len(spans(t)) for t in base_txt)
    n_span_o = sum(len(spans(t)) for t in orph_txt)
    same = sum(1 for k in keys for _p, s in spans(tx[k]["base"]) if s in tx[k]["new"])
    dC = [tx[k]["ax_new"]["C"] - tx[k]["ax_src"]["C"] for k in keys]
    dlen = [tx[k]["dlen"] for k in keys]

    res = {
        "meta": {"n_text": len(keys),
                 "construct": "喻体片段的跨篇重复度（臂内文档频率均值）",
                 "why_not_idf": "套话词在科幻语料里 df=0 会被算成最罕见，小语料内做不了罕见度",
                 "source": "results/qq_p163_orphan_texts.json"},
        "repetition_simlen_mean": round(float(sb.mean()), 3),
        "repetition_orphan_mean": round(float(so.mean()), 3),
        "repetition_ratio": round(float(so.mean() / sb.mean()), 2) if sb.mean() else None,
        "repetition_delta_mean": round(float(so.mean() - sb.mean()), 3),
        "control_wholetext_simlen": round(float(wb.mean()), 3),
        "control_wholetext_orphan": round(float(wo.mean()), 3),
        "control_wholetext_delta": round(float(wo.mean() - wb.mean()), 3),
        "n_texts_vehicle_more_repetitive": int(sum(1 for x in per if x > 0)), "n_texts_paired": len(per),
        "n_span_simlen": n_span_b, "n_span_orphan": n_span_o,
        "span_unchanged_rate": round(same / max(1, n_span_b), 4),
        "dC_mean": round(float(np.mean(dC)), 3), "dC_abs_max": round(float(max(abs(x) for x in dC)), 3),
        "dlen_median_abs": round(float(np.median([abs(x) for x in dlen])), 1),
    }
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    print("=== P163 操纵有效性（%d 篇） ===" % len(keys))
    print("  喻体片段 %d → %d；原样保留率 %.1f%%" % (n_span_b, n_span_o, 100 * res["span_unchanged_rate"]))
    print("  喻体跨篇重复度：simlen %.3f → orphan %.3f（**%.2f×**，差 %+.3f）"
          % (sb.mean(), so.mean(), res["repetition_ratio"] or 0, res["repetition_delta_mean"]))
    print("  控制（整篇文本重复度）：simlen %.3f → orphan %.3f（差 %+.3f）"
          % (wb.mean(), wo.mean(), res["control_wholetext_delta"]))
    print("  逐篇喻体更套话的篇数 %d/%d" % (res["n_texts_vehicle_more_repetitive"], len(per)))
    print("  C 轴：均值 %+.3f，绝对值最大 %.3f；篇幅 |Δ| 中位 %.1f 字"
          % (res["dC_mean"], res["dC_abs_max"], res["dlen_median_abs"]))
    ok_rep = (so.mean() - sb.mean()) > 0
    ok_ctl = abs(res["control_wholetext_delta"]) < abs(res["repetition_delta_mean"]) / 2
    ok_c = res["dC_abs_max"] <= 3
    print("\n判定：喻体套话化 %s / 控制通过(整体文风未动) %s / C 密度保持 %s"
          % ("✅" if ok_rep else "❌", "✅" if ok_ctl else "⚠️", "✅" if ok_c else "❌"))
    print("已写 %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
