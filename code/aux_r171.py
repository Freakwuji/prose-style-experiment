# -*- coding: utf-8 -*-
"""辅助侧 R171：完形填空——判者对哪段文本的用词更可预测？

假设：R101 由 deepseek 生成、判者也是 deepseek。若判者偏爱「接近自己生成分布」的文本
（分布级同源偏爱，不同于 R158 的族别对照），则应表现为**判者更能猜中 R101 被挖掉的字**。
这与我之前用刘慈欣语料算的 bigram 意外度不同——那个背景语料对 R101 的器械词汇天然不利。

设计：每段挖 10 个空（句内 8–12 字连续片段，非句首非句末），让判者只补该片段；
指标：完全命中数、字符级 F1 均值。R101-s1 与真人 r6-s1 各 10 空 = 20 次调用（cap=48）。
  - 若判者对 R101 的命中率显著更高 ⇒ 支持「判者偏爱自己分布内的文本」，也解释 16/16；
  - 若差不多 ⇒ 分布级同源偏爱也不是主因，可再排除一项。
"""
from __future__ import annotations

import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r171.json"
Q = ("下面是一段中文小说片段，其中用【】标出了被挖掉的一小段文字（8–12 字）。"
     "请只写出你认为被挖掉的那段文字，不要解释。")
TEXTS = {
    "R101-s1": ROOT / "results/samples_r97/s1n12.md",
    "真人-s1": ROOT / "evals/blind/r6/src/s1.txt",
}
N_BLANKS = 10


def make_blanks(t: str, n: int) -> list[tuple[str, str]]:
    """返回 (挖空后的全文, 原文片段)。片段取句内 8–12 字，避开句首 3 字与句末。"""
    flat = re.sub(r"\s+", "", t)
    cuts = []
    for m in re.finditer(r"[。！？]", flat):
        end = m.start()
        if end < 16:
            continue
        start = end - 10
        cuts.append((start, edge(flat, start, end)))
        if len(cuts) >= n:
            break
    out = []
    for start, gold in cuts:
        masked = flat[:start] + "【】" + flat[start + len(gold):]
        out.append((masked, gold))
    return out


def edge(t: str, start: int, end: int) -> str:
    seg = t[start:end]
    return seg if len(seg) >= 8 else t[start - 2:end]


def f1(a: str, b: str) -> float:
    a, b = re.sub(r"\s+", "", a or ""), re.sub(r"\s+", "", b or "")
    if not a or not b:
        return 0.0
    sm = SequenceMatcher(None, a, b)
    m = sum(bl.size for bl in sm.get_matching_blocks())
    if m == 0:
        return 0.0
    p, r = m / len(a), m / len(b)
    return 2 * p * r / (p + r)


def main() -> None:
    doc = P.load()
    res = {}
    for name, p in TEXTS.items():
        blanks = make_blanks(p.read_text(encoding="utf-8"), N_BLANKS)
        hit = 0
        scores = []
        for i, (masked, gold) in enumerate(blanks):
            k = f"{name}|b{i}"
            if P.get(doc, "R171", k) is None:
                raw = P.ask(f"{Q}\n\n{masked}", cap=64, effort="none")
                ans = re.split(r"[\n。]", (raw or "").strip())[0]
                ans = re.sub(r"【|】|被挖掉的那段文字[:：]?", "", ans).strip()
                P.put(doc, "R171", k, {"gold": gold, "ans": ans[:24], "f1": f1(ans, gold)})
            v = P.get(doc, "R171", k)
            scores.append(v["f1"])
            hit += int(re.sub(r"\s+", "", v["ans"]) == re.sub(r"\s+", "", gold))
        res[name] = {"exact": hit, "n": len(scores), "f1": sum(scores) / len(scores)}
        print(f"{name:8s} 完全命中 {hit}/{len(scores)}  平均字符F1 {res[name]['f1']:.3f}")
        for i, (masked, gold) in enumerate(blanks[:3]):
            v = P.get(doc, "R171", f"{name}|b{i}")
            print(f"    金标“{gold}” → 答“{v['ans']}”（F1 {v['f1']:.2f}）")
    (ROOT / "results" / "aux_r171_summary.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n判读：命中率/F1 明显更高的一方 = 判者更「可预测」的文本。")


if __name__ == "__main__":
    main()
