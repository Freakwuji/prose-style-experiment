# -*- coding: utf-8 -*-
"""R126：1–100 刻度重打分 —— 检验"默认 7 分"吸引子是否由刻度粒度造成。

同一批文本（real 14、d_uneven 10、meta 6）用 1–100 刻度重打分，
比较：组均值、组内 SD、与 1–10 分数的 Spearman 相关、真人与臂的分差是否放大。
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
from scipy.stats import mannwhitneyu, spearmanr  # noqa: E402

PROMPT = ("下面是一段中文小说片段。请只给出一个 1–100 的整数分数，"
          "表示它在文风上与刘慈欣已发表作品的相似程度（1 = 完全不像，100 = 非常像）。"
          "只回答数字，不要解释。\n\n")
S66 = ROOT / "results" / "samples_r66"
S125 = ROOT / "results" / "samples_r125"


def get_score(doc, tag: str, i: int, text: str) -> int | None:
    k = f"{tag}|{i}"
    v = P.get(doc, "R126", k)
    if v is None:
        r = P.ask(PROMPT + text, "deepseek-flash")
        m = re.search(r"\b(100|[1-9][0-9]?)\b", r or "")
        v = {"score": int(m.group(1)) if m else None, "raw": (r or "")[:30]}
        P.put(doc, "R126", k, v)
        time.sleep(0.8)
    return v.get("score") if isinstance(v, dict) else None


def main():
    doc = P.load()
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    groups = {
        "real_刘": ([raw[i * 5000:i * 5000 + 900] for i in range(14)], "R123"),
        "d_uneven": ([p.read_text(encoding="utf-8")[:1300] for p in sorted(S66.glob("s*du.md"))], "R123"),
        "meta": ([p.read_text(encoding="utf-8")[:1300] for p in sorted(S125.glob("meta_*.md"))], "R125"),
    }
    out = {}
    print(f"{'来源':<10}{'n':>3}{'1–100 均分':>12}{'SD':>7}   明细")
    for name, (texts, old_rnd) in groups.items():
        sc = [s for i, t in enumerate(texts) if (s := get_score(doc, name, i, t)) is not None]
        out[name] = sc
        if sc:
            print(f"{name:<10}{len(sc):>3}{st.mean(sc):>12.1f}{st.stdev(sc):>7.1f}   {sc}")

    # 与 1–10 的相关
    pairs = []
    for name, (texts, old_rnd) in groups.items():
        for i in range(len(texts)):
            a = P.get(doc, old_rnd, f"{name}|{i}")
            b = P.get(doc, "R126", f"{name}|{i}")
            if isinstance(a, dict) and isinstance(b, dict) and a.get("score") and b.get("score"):
                pairs.append((a["score"], b["score"]))
    if len(pairs) > 3:
        rho, p = spearmanr([x for x, _ in pairs], [y for _, y in pairs])
        print(f"\n  1–10 与 1–100 的逐条相关：ρ={rho:.2f}（p={p:.4f}，n={len(pairs)}）")
    if out.get("real_刘") and out.get("d_uneven"):
        u, p = mannwhitneyu(out["real_刘"], out["d_uneven"], alternative="greater")
        print(f"  real > d_uneven：{st.mean(out['real_刘']):.1f} vs {st.mean(out['d_uneven']):.1f}，U={u:.1f}，p={p:.4f}")
    if out.get("real_刘") and out.get("meta"):
        u, p = mannwhitneyu(out["real_刘"], out["meta"], alternative="two-sided")
        print(f"  real vs meta：{st.mean(out['real_刘']):.1f} vs {st.mean(out['meta']):.1f}，U={u:.1f}，p={p:.4f}")


if __name__ == "__main__":
    main()
