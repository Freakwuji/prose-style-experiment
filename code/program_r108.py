# -*- coding: utf-8 -*-
"""R108：单次判定的可靠性 —— 12 对 × 双向 × 3 次重复（72 次）。

输出：每对的一致率、总体「三次全同」比例、以及用三次多数票重算的胜率
（与单次读数对比，看噪声把结论拉偏了多少）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"


def r108(doc):
    pairs = P.build_pairs(P.r44_files(), P.tfiles(), n_per=2, limit=12)
    per_item = []
    for key, left, right in pairs:
        rec = {"key": key}
        for order in ("AB", "BA"):
            a, b = (left, right) if order == "AB" else (right, left)
            votes = []
            for rep in range(3):
                k = f"{key}|{order}|{rep}"
                v = P.get(doc, "R108", k)
                if v is None:
                    v = P.letter(P.ask(f"{Q_L}\n\n【A】\n{a}\n\n【B】\n{b}"))
                    P.put(doc, "R108", k, {"pick": v})
                    P.time.sleep(0.8)
                votes.append(v["pick"] if isinstance(v, dict) else v)
            rec[order] = votes
        per_item.append(rec)

    def left_won(order: str, pick: str) -> bool:
        return (pick == "A") if order == "AB" else (pick == "B")

    single = maj = 0
    both_agree_AB = both_agree_BA = 0
    for rec in per_item:
        for order in ("AB", "BA"):
            vs = [v for v in rec[order] if v in ("A", "B")]
            if not vs:
                continue
            wins = sum(left_won(order, v) for v in vs) / len(vs)
            single += 1 if wins > 0.5 else 0
            maj += 1 if wins > 0.5 else 0
            if order == "AB":
                both_agree_AB += 1 if len(set(vs)) == 1 else 0
            else:
                both_agree_BA += 1 if len(set(vs)) == 1 else 0
    n = len(per_item) * 2
    print(f"\n=== R108 可靠性（{len(per_item)} 对 × 双向 × 3 次）===")
    print(f"  三次全同：AB 侧 {both_agree_AB}/{len(per_item)}，BA 侧 {both_agree_BA}/{len(per_item)}")
    print(f"  多数票左臂胜：{maj}/{n} = {maj/max(n,1):.1%}")


if __name__ == "__main__":
    r108(P.load())
