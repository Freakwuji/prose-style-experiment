# -*- coding: utf-8 -*-
"""R95：判者自洽性 —— 同一提示词连发 6 次，统计答案一致性。

取 3 组配对（H 问句的 real/r44 一组、L 问句的 r44/t 一组、L 问句的 c/t 一组），
每组两种呈现顺序，各 6 次重复 ⇒ 36 次调用。
若同一提示词答案不一致率很高，则今天全天的小样本 A/B 结论都需要按"重复取样"重做。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

Q_H = "下面两段中文小说片段，哪一段更像一位人类作家写的？只回答 A 或 B。"
Q_L = "下面两段中文小说片段，哪一段更像刘慈欣已发表作品的文风？只回答 A 或 B。"


def r95(doc):
    real = P.real_files()
    r44 = P.r44_files()
    t = P.tfiles()
    c = P.cfiles()
    cases = [
        ("H_real_r44", Q_H, real[0].read_text(encoding="utf-8"), r44[0].read_text(encoding="utf-8")),
        ("L_r44_t", Q_L, r44[0].read_text(encoding="utf-8"), t[0].read_text(encoding="utf-8")),
        ("L_c_t", Q_L, c[0].read_text(encoding="utf-8"), t[0].read_text(encoding="utf-8")),
    ]
    for name, q, x, y in cases:
        for order, a, b in (("AB", x, y), ("BA", y, x)):
            ans = []
            for rep in range(6):
                k = f"{name}|{order}|{rep}"
                if P.get(doc, "R95", k) is not None:
                    ans.append(doc["data"]["R95"][k]["pick"])
                    continue
                v = P.letter(P.ask(f"{q}\n\n【A】\n{a}\n\n【B】\n{b}"))
                P.put(doc, "R95", k, {"pick": v})
                ans.append(v)
                P.time.sleep(0.8)
            print(f"  {name} {order}: {ans}  一致率 {max(ans.count('A'), ans.count('B'))}/6")


if __name__ == "__main__":
    r95(P.load())
