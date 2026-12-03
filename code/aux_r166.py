# -*- coding: utf-8 -*-
"""辅助侧 R166：绝对打分能否替代成对比较（规避位置默认）。

问题：L 帧 A/A 默认 92%，成对比较里「合计胜率」几乎被默认吃掉（§19.4）。
若判者能对**单段文本独立打分**，就完全绕开位置偏置——这是仪器层面的解法。

设计：8 段文本 × 3 重复，问句「0–10 分，这段有多像刘慈欣已发表作品的文风？只回答一个整数」。
报告：每段的均值/标准差/极差（重复性）、组均值排序、以及「真人 vs R101」的差距。
判读：
  - 若组均值把真人排在 R101 明显之上 ⇒ 绝对打分比成对比较更接近人评（仪器可用）；
  - 若 R101 ≥ 真人 ⇒ 与 H 帧同病，仅证明判者本身如此，与仪器形式无关（更有力的结论）；
  - 若同段 3 次极差 ≥3 分 ⇒ 重复性太差，仪器不可用。

调用：8 段 × 3 = 24 次。
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r166.json"
Q = "下面是一段中文小说片段。请打分：它有多像刘慈欣已发表作品的文风？0 到 10 分，只回答一个整数。"
TEXTS = {
    "R101-s1": ROOT / "results/samples_r97/s1n12.md",
    "R101-s2": ROOT / "results/samples_r97/s2n12.md",
    "真人-s1": ROOT / "evals/blind/r6/src/s1.txt",
    "真人-s2": ROOT / "evals/blind/r6/src/s2.txt",
    "真人-s3": ROOT / "evals/blind/r6/src/s3.txt",
    "真人-s4": ROOT / "evals/blind/r6/src/s4.txt",
    "N4-s1": ROOT / "results/eval_texts_h6/n4_s1.md",
    "qwen-r145": ROOT / "results/samples_r145/qwen38flash_1.md",
}


def get_score(txt: str) -> int | None:
    m = re.search(r"(?:^|[^\d])(10|[0-9])(?![\d])", txt or "")
    return int(m.group(1)) if m else None


def main() -> None:
    doc = P.load()
    for name, p in TEXTS.items():
        body = p.read_text(encoding="utf-8")[:1800]
        for rep in range(3):
            k = f"{name}|r{rep}"
            if P.get(doc, "R166S", k) is not None:
                continue
            raw = P.ask(f"{Q}\n\n{body}", cap=600, effort="none")
            P.put(doc, "R166S", k, {"raw": (raw or "").strip()[:80], "score": get_score(raw)})

    rows = {k: v for k, v in doc["data"].get("R166S", {}).items() if isinstance(v, dict)}
    by = {}
    for k, v in rows.items():
        name = k.split("|")[0]
        by.setdefault(name, []).append(v.get("score"))
    print(f"\n{'段':10s} {'均值':>5s} {'标准差':>6s} {'极差':>5s}  分数")
    order = []
    for name in TEXTS:
        ss = [s for s in by.get(name, []) if isinstance(s, int)]
        if not ss:
            print(f"{name:10s} 无有效分")
            continue
        m = st.mean(ss)
        sd = st.pstdev(ss) if len(ss) > 1 else 0
        order.append((m, name))
        print(f"{name:10s} {m:5.2f} {sd:6.2f} {max(ss) - min(ss):5d}  {ss}")
    print("\n按均值排序：")
    for m, name in sorted(order, reverse=True):
        print(f"  {m:5.2f}  {name}")
    real = [m for m, n in order if n.startswith("真人")]
    r101 = [m for m, n in order if n.startswith("R101")]
    if real and r101:
        print(f"\n真人均值 {st.mean(real):.2f} vs R101 均值 {st.mean(r101):.2f} "
              f"⇒ 差 {st.mean(real) - st.mean(r101):+.2f} 分（正数=判者把真人排得更高，符合人评）")


def txt_txt(x: str) -> str:
    return x


if __name__ == "__main__":
    main()
