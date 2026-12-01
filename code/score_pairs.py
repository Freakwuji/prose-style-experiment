# -*- coding: utf-8 -*-
"""配对盲测计分：判者更常选 D（两块）还是 A（底座）？

随机 = 50%。这是本语料上**唯一不受 OCR 噪声污染**的测法：
选项全是机器文本（无错字），错字只出现在参照里，因此不能当作选项偏好的依据。

用法：python code/score_pairs.py
产出：results/r6b_pairs.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"
TAG = sys.argv[1] if len(sys.argv) > 1 else "pairs"
BL = ROOT / "evals" / "blind" / TAG

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def binom_two_sided(k: int, n: int, p: float = 0.5) -> float:
    """精确二项检验（双尾）。"""
    if n == 0:
        return 1.0
    def pmf(i: int) -> float:
        return math.comb(n, i) * p ** i * (1 - p) ** (n - i)
    obs = pmf(k)
    return min(1.0, sum(pmf(i) for i in range(n + 1) if pmf(i) <= obs + 1e-12))


def main() -> int:
    # 答案键已移出题目目录（防判者偷看）：先找 results/blind_keys/，再回退旧位置
    kp = ROOT / "results" / "blind_keys" / f"{TAG}.json"
    if not kp.exists():
        kp = BL / "_key.json"
    key = json.loads(kp.read_text(encoding="utf-8"))
    files = sorted(BL.glob("ans_*.json"))
    if not files:
        print("!! 没有答案文件", file=sys.stderr)
        return 1
    # 比对臂名：pairs 包=D，r7 包=E，r8 包=F，r9 包=G（取 key 里存在的最高一档）
    any_key = next(iter(key.values()))
    TREAT = next((a for a in ("H", "G", "F", "E") if f"{a}_label" in any_key), "D")
    print("=" * 84)
    print(f"R6b 配对盲测（{TAG}）：哪一份更接近参照（{TREAT} 干预臂 vs 上一版）｜随机 50%")
    print("=" * 84)
    kD = n = 0
    per_scene: dict[str, list[str]] = {}
    for f in files:
        ans = json.loads(f.read_text(encoding="utf-8"))
        picks = []
        for q in sorted(key):
            if q not in ans:
                continue
            v = key[q]
            got = ans[q]
            which = TREAT if got == v[f"{TREAT}_label"] else "A"
            picks.append(which)
            per_scene.setdefault(v["scene"], []).append(which)
            n += 1
            kD += which == TREAT
        print(f"\n{f.stem}：{' '.join(f'{q}={ans[q]}' for q in sorted(key) if q in ans)}")
        print(f"   → 选 {TREAT} {picks.count(TREAT)}，选 A {picks.count('A')}"
              f"  （{'、'.join(picks)}）")
    rate = kD / max(n, 1)
    p = binom_two_sided(kD, n)
    print("\n" + "-" * 84)
    print(f"合计：选 {TREAT} {kD}/{n} = {100 * rate:.0f}%（随机期望 50%），精确二项 p = {p:.4f}")
    print("逐场景：")
    for s, v in sorted(per_scene.items()):
        print(f"  {s}: {TREAT} {v.count(TREAT)}/{len(v)}")
    print("\n怎么读：")
    if n < 8:
        print(f"  · 只有 {n} 次判断，功效很低：即使真偏好 75%，也要 ~14 次才能稳定检出。结论只能是「本次未检出」。")
    if rate >= 0.70:
        print("  · 判者明显偏向 D → 两块配方在文体上确实更接近作者（与 D 指标停在 P99 不矛盾：两者测的东西不同）")
    elif rate <= 0.30:
        print("  · 判者明显偏向 A → 配方**把文本推远了**，这是负面结果，必须记账")
    else:
        print("  · 接近 50% → 配方没动到判者能感知的东西；与 D 作者停在 P99 一致")

    out = {"tag": TAG, "treat": TREAT, "n": n, "chose_treat": kD, "rate": round(rate, 3),
           "p_binom": round(p, 4),
           "per_scene": {s: [v.count(TREAT), len(v)] for s, v in per_scene.items()},
           "judges": [f.stem for f in files]}
    (RES / f"pairs_{TAG}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    print(f"\n写入 {RES / f'pairs_{TAG}.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
