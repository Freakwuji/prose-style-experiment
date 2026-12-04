# -*- coding: utf-8 -*-
"""句长分布形状：人机差异到底在"位置"还是在"离散度"。

背景（R344 途中发现）：`q` 臂均长 27.30 已接近甚至高于人类 25.63，
但 `sent_p90` 只有 34.83（人类 46.11）、45+ 字句 0.67（人类 6.0）。
=> 人机差别可能不在均值，而在**分布的胖尾与散布**：人同时写很短的句子和很长的句子，
我们生成的是"长度整齐"的文本。

本脚本对任一目录出：句长均值 / 尾分位 / SD / 短句占比 / 长句占比 / 基尼-变异系数。

用法：
  python -X utf8 code/sent_shape.py results/gen_v9/q
  python -X utf8 code/sent_shape.py --corpus        # 人类 vs 机器锚
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import metric_screen as M                         # noqa: E402
from metrics_v2 import hz, sents                  # noqa: E402


def shape(text: str) -> dict:
    L = [hz(s) for s in sents(text)]
    if len(L) < 5:
        return {}
    m = st.mean(L)
    sd = st.pstdev(L)
    return {
        "n": len(L),
        "mean": m,
        "sd": sd,
        "cv": sd / m if m else 0.0,
        "p10": M._pctl(L, 0.10),
        "p50": M._pctl(L, 0.50),
        "p90": M._pctl(L, 0.90),
        "short10": sum(1 for x in L if x <= 10) / len(L),
        "short15": sum(1 for x in L if x <= 15) / len(L),
        "long40": sum(1 for x in L if x >= 40) / len(L),
        "long45": sum(1 for x in L if x >= 45) / len(L),
        "max": max(L),
    }


HDR = ("%-10s %5s %7s %7s %7s %7s %7s %7s %7s %7s"
       % ("来源", "句数", "均长", "SD", "CV", "p10", "p50", "p90", "≤15占比", "≥40占比"))


def row(label: str, sh: dict) -> str:
    return ("%-10s %5d %7.2f %7.2f %7.3f %7.1f %7.1f %7.1f %8.3f %8.3f"
            % (label, sh["n"], sh["mean"], sh["sd"], sh["cv"],
               sh["p10"], sh["p50"], sh["p90"], sh["short15"], sh["long40"]))


def agg(shapes: list[dict]) -> dict:
    keys = ["n", "mean", "sd", "cv", "p10", "p50", "p90", "short15", "long40", "long45", "max"]
    return {k: st.mean([s[k] for s in shapes]) for k in keys}


def main() -> int:
    print(HDR)
    if "--corpus" in sys.argv or len(sys.argv) == 1:
        corp = json.loads((ROOT / "results" / "corpus_v2.json").read_text(encoding="utf-8"))
        for label in ("human", "machine"):
            sh = agg([shape(d["text"]) for d in corp[label]])
            print(row(label, sh))
        if "--corpus" in sys.argv:
            return 0

    if len(sys.argv) > 1 and sys.argv[1].startswith("results"):
        d = ROOT / sys.argv[1]
        shapes = []
        for p in sorted(d.glob("*.md")):
            s = shape(p.read_text(encoding="utf-8"))
            if s:
                shapes.append(s)
                print(row(p.stem, s))
        if len(shapes) > 1:
            print(row("**合计**", agg(shapes)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
