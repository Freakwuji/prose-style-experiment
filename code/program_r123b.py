# -*- coding: utf-8 -*-
"""R123b：打分口径扩样 + 统计检验（复用 R123 缓存，只补新样本）。"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU  # noqa: E402
from scipy.stats import mannwhitneyu  # noqa: E402

PROMPT = ("下面是一段中文小说片段。请只给出一个 1–10 的整数分数，"
          "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，10 = 非常像）。"
          "只回答数字，不要解释。\n\n")
S28 = ROOT / "results" / "samples_r28"
S44 = ROOT / "results" / "samples_r44"
S66 = ROOT / "results" / "samples_r66"


def score(text: str, tag: str, i: int, doc) -> int | None:
    k = f"{tag}|{i}"
    v = P.get(doc, "R123", k)
    if v is None:
        raw = P.ask(PROMPT + text, "deepseek-flash")
        m = re.search(r"\b(10|[1-9])\b", raw or "")
        v = {"score": int(m.group(1)) if m else None, "raw": (raw or "")[:40]}
        P.put(doc, "R123", k, v)
        P.time.sleep(0.8)
    return v.get("score") if isinstance(v, dict) else None


def main():
    doc = P.load()
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    groups = {
        "real_刘": [raw[i * 5000:i * 5000 + 900] for i in range(14)],
        "d_uneven": [p.read_text(encoding="utf-8")[:1300] for p in sorted(S66.glob("s*du.md"))],
        "r44": [p.read_text(encoding="utf-8")[:1300] for p in sorted(S44.glob("s*r44.md"))],
        "d": [p.read_text(encoding="utf-8")[:1300] for p in sorted(S28.glob("s?d.md"))],
    }
    rows: dict[str, list[int]] = {}
    print(f"{'来源':<10}{'n':>3}{'均分':>7}{'SE':>6}  明细")
    for name, texts in groups.items():
        sc = []
        for i, t in enumerate(texts):
            s = score(t, name, i, doc)
            if s is not None:
                sc.append(s)
            else:
                print(f"  {name}_{i} 无分数")
        rows[name] = sc
        if sc:
            se = st.stdev(sc) / len(sc) ** 0.5 if len(sc) > 1 else 0
            print(f"{name:<10}{len(sc):>3}{st.mean(sc):>7.2f}{se:>6.2f}  {sc}")

    print("\n  Mann-Whitney vs real_刘：")
    for name in ("d_uneven", "r44", "d"):
        if rows.get(name) and rows.get("real_刘"):
            u, p = mannwhitneyu(rows["real_刘"], rows[name], alternative="greater")
            print(f"    real > {name}: U={u:.1f}, p={p:.4f}")
    print("\n  臂间：")
    for a, b in (("d_uneven", "r44"), ("d_uneven", "d"), ("r44", "d")):
        if rows.get(a) and rows.get(b):
            u, p = mannwhitneyu(rows[a], rows[b], alternative="two-sided")
            print(f"    {a} vs {b}: U={u:.1f}, p={p:.4f}")


if __name__ == "__main__":
    main()
