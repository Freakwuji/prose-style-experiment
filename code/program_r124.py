# -*- coding: utf-8 -*-
"""R124：打分口径的跨批次稳定性 —— 同一批文本在新一轮重新打分。

与 R123 的记录逐条配对比较：均值漂移、逐条相关系数（Spearman）、以及"真人 vs d_uneven"的
分差是否复现。若不稳，则 v3.12 的"结论级首选"需要附加条件。
"""
from __future__ import annotations

import re
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

PROMPT = ("下面是一段中文小说片段。请只给出一个 1–10 的整数分数，"
          "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，10 = 非常像）。"
          "只回答数字，不要解释。\n\n")
S66 = ROOT / "results" / "samples_r66"


def main():
    doc = P.load()
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    texts = {
        "real_刘": [raw[i * 5000:i * 5000 + 900] for i in range(14)],
        "d_uneven": [p.read_text(encoding="utf-8")[:1300] for p in sorted(S66.glob("s*du.md"))],
    }
    pairs = []
    for name, ts in texts.items():
        for i, t in enumerate(ts):
            k = f"{name}|{i}"
            old = P.get(doc, "R123", k)
            old_s = old.get("score") if isinstance(old, dict) else None
            v = P.get(doc, "R124", k)
            if v is None:
                r = P.ask(PROMPT + t, "deepseek-flash")
                m = re.search(r"\b(10|[1-9])\b", r or "")
                new_s = int(m.group(1)) if m else None
                P.put(doc, "R124", k, {"score": new_s})
                time.sleep(0.8)
            else:
                new_s = v.get("score") if isinstance(v, dict) else None
            if old_s is not None and new_s is not None:
                pairs.append((name, i, old_s, new_s))

    if not pairs:
        print("  无可配对记录")
        return
    for name in ("real_刘", "d_uneven"):
        sub = [(a, b) for n, _, a, b in pairs if n == name]
        if sub:
            print(f"  {name:<10} n={len(sub)} R123 均值 {st.mean(a for a,_ in sub):.2f} → R124 {st.mean(b for _,b in sub):.2f}")
    rho, p = spearmanr([a for _, _, a, _ in pairs], [b for _, _, _, b in pairs])
    diff = [b - a for _, _, a, b in pairs]
    print(f"  逐条相关：Spearman ρ={rho:.2f}（p={p:.4f}），平均漂移 {st.mean(diff):+.2f}")

    def gap(round_scores: dict[str, list[int]]) -> float:
        return st.mean(round_scores["real_刘"]) - st.mean(round_scores["d_uneven"])

    old_g = {n: [a for m, _, a, _ in pairs if m == n] for n in ("real_刘", "d_uneven")}
    new_g = {n: [b for m, _, _, b in pairs if m == n] for n in ("real_刘", "d_uneven")}
    print(f"  真人与 d_uneven 的分差：R123 {gap(old_g):.2f} → R124 {gap(new_g):.2f}")


if __name__ == "__main__":
    main()
