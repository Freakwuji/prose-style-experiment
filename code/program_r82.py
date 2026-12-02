# -*- coding: utf-8 -*-
"""R82：L 问句的措辞稳健性（三种说法）。

L1 = 更像刘慈欣已发表作品的文风（现行口径）
L2 = 更可能是刘慈欣本人写的
L3 = 更像科幻小说名家已发表作品（体裁级，不含作者）
每组对比：d vs t（16 对）、real vs d（16 对），双向 ⇒ 每措辞 64 次，共 192 次。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

S28 = ROOT / "results" / "samples_r28"
WORDINGS = {
    "L1": "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。",
    "L2": "下面两段中文小说片段，哪一段更可能是刘慈欣本人写的？只回答 A 或 B。",
    "L3": "下面两段中文小说片段，哪一段更像科幻小说名家已发表作品？只回答 A 或 B。",
}


def r82(doc):
    d = [S28 / f"s{i}d.md" for i in range(1, 7) if (S28 / f"s{i}d.md").exists()]
    p_dt = P.build_pairs(d, P.tfiles(), n_per=2, limit=16)
    p_rd = P.build_pairs(P.real_files(), d, n_per=2, limit=12)
    for w, q in WORDINGS.items():
        P.run(doc, f"R82{w}a", p_dt, {"Q": q}, "deepseek-flash", f"d vs t（{w}）")
        P.run(doc, f"R82{w}b", p_rd, {"Q": q}, "deepseek-flash", f"real vs d（{w}）")


if __name__ == "__main__":
    r82(P.load())
