# -*- coding: utf-8 -*-
"""正反双版本配对的评分器。

输出四件事：
  1. 变体胜率（n 与二项 p、BF₁₀）；
  2. **按顺序拆开**——正反两版各自的胜率。若两版差别大，说明位置效应没抵消干净；
  3. **位置偏好**：全体判者选「甲」的比例（0.5 为无偏好）；
  4. **有效判者数**：不同答案向量的个数。同一路由 + 思考模式不吃 temperature 时这个数会远小于名义人数。

用法：python code/score_balanced.py r14m2
"""
from __future__ import annotations

import json
import sys
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def binom_tail(k: int, n: int, p: float = 0.5) -> float:
    pk = comb(n, k) * p ** k * (1 - p) ** (n - k)
    return sum(comb(n, i) * p ** i * (1 - p) ** (n - i)
               for i in range(n + 1)
               if comb(n, i) * p ** i * (1 - p) ** (n - i) <= pk * (1 + 1e-12))


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "r14m2"
    key = json.loads((RES / "blind_keys" / f"{tag}.json").read_text(encoding="utf-8"))
    assign = key.pop("_assign")
    BL = ROOT / "evals" / "blind" / tag
    J = {p.stem.replace("ans_", ""): json.loads(p.read_text(encoding="utf-8"))
         for p in sorted(BL.glob("ans_*.json"))}
    if not J:
        print("没有答案文件"); return 1

    rows, hit, n = [], 0, 0
    by_order: dict[int, list[int]] = {0: [0, 0], 1: [0, 0]}
    jia = 0
    for jname, ans in J.items():
        for q, pick in ans.items():
            if q not in key:
                continue
            k = key[q]
            ok = int(pick == k["var_label"])
            hit += ok; n += 1
            by_order[k["order"]][0] += ok
            by_order[k["order"]][1] += 1
            jia += int(pick == "甲")
            rows.append((jname, q, k["variant"], k["scene"], k["order"], k["var_label"], pick, ok))

    print(f"包 {tag}｜判者 {len(J)} 位｜判读 {n} 次")
    for r in rows:
        print(f"  {r[0]} {r[1]} {r[2]}/{r[3]} 顺序{r[4]}（变体在{r[5]}）选{r[6]} "
              f"{'✓变体' if r[7] else '×参照臂'}")
    print(f"\n变体胜率 {hit}/{n} = {hit/n:.1%}（随机 50%）｜二项 p={binom_tail(hit, n):.4f}"
          f"｜BF₁₀={(1/(n+1))/(comb(n,hit)*0.5**n):.2f}")
    for o in (0, 1):
        h, m = by_order[o]
        if m:
            print(f"  顺序{o}（变体在{'甲乙'[o]}）：{h}/{m} = {h/m:.1%}")
    print(f"位置偏好：选甲的次数 {jia}/{n} = {jia/n:.1%}（0.5 为无偏好）")
    vecs = {tuple(sorted(a.items())) for a in J.values()}
    print(f"有效判者数 {len(vecs)}/{len(J)}（答案向量去重后）")
    miss = [q for q in assign.values() for q in q][:0]
    return 0


if __name__ == "__main__":
    sys.exit(main())
