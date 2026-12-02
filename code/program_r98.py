# -*- coding: utf-8 -*-
"""R98：H 问句的措辞稳健性 —— 倒置是否只对"更像人类作家"这一种问法成立。

三种"人类性"问法，同一配对（r44 vs 刘慈欣 excerpts_0，即 R45 里 r44 胜 79% 的那组）：
  H1 哪一段更像一位人类作家写的？（基准）
  H2 哪一段不是 AI 生成的？
  H3 哪一段读起来更自然？
各 12 对 × 双向 = 24 次。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

Q = {
    "H1": "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。",
    "H2": "下面两段中文小说片段，哪一段不是 AI 生成的？只回答 A 或 B。",
    "H3": "下面两段中文小说片段，哪一段读起来更自然？只回答 A 或 B。",
}


def r98(doc):
    for name, q in Q.items():
        P.run(doc, f"R98{name}", P.build_pairs(P.r44_files(), P.real_files(), n_per=1, limit=12),
              {"Q": q}, "deepseek-flash", f"r44 vs 刘慈欣片段（{name}）")


if __name__ == "__main__":
    r98(P.load())
