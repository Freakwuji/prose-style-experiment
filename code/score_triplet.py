# -*- coding: utf-8 -*-
"""R11 三选一计分：认原件命中率 + 全机控制题的「制造答案」检验。

真题：每题三份（原件 / H_rep1 / G），随机位。命中 = 选中 `original_label`。随机基线 1/3。
控制题：三份全是机器（H_rep2 / E / D），**没有原件**。控制题不能算命中，
  它回答的是「判者会不会在没有原件时仍然高一致地选出一份」——若是，说明他用的不是原作线索。

输出：
  · 真题命中率（合并 + 分场景 + 分判者），二项检验 vs 1/3。
  · 未命中时选的是 H 还是 G（误判方向）。
  · 控制题：每题选项分布 + 最高票占比（若 = 100%，判者在制造答案）。
  · 一致性：判者间 Cohen's kappa（两两平均）。

用法：python code/score_triplet.py r11
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def binom_two_sided(k: int, n: int, p0: float) -> float:
    from math import comb
    def pmf(i: int) -> float:
        return comb(n, i) * p0 ** i * (1 - p0) ** (n - i)
    obs = pmf(k)
    return min(1.0, sum(pmf(i) for i in range(n + 1) if pmf(i) <= obs + 1e-12))


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    cats = set(a) | set(b)
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return 0.0 if pe == 1 else (po - pe) / (1 - pe)


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "r11"
    key = json.loads((RES / "blind_keys" / f"{tag}.json").read_text(encoding="utf-8"))
    BL = ROOT / "evals" / "blind" / tag
    judges = {}
    for p in sorted(BL.glob("ans_*.json")):
        judges[p.stem.replace("ans_", "")] = json.loads(p.read_text(encoding="utf-8"))
    if not judges:
        print("!! 没有 ans_*.json")
        return 1

    real = [q for q in sorted(key) if not key[q]["control"]]
    ctrl = [q for q in sorted(key) if key[q]["control"]]
    print("=" * 92)
    print(f"R11 三选一（{tag}）：{len(judges)} 位判者 × {len(real)} 真题 + {len(ctrl)} 控制题｜随机基线 1/3 = 33.3%")
    print("=" * 92)

    hits, n_real = 0, 0
    per_q = {q: {"hit": 0, "n": 0, "pick": {}} for q in real}
    per_j = {j: [0, 0] for j in judges}
    print(f"{'题':<5}{'场景':<5}{'原件位':>7}{'命中':>6}{'n':>4}   未命中时选的是")
    for q in real:
        o = key[q]["original_label"]
        picks = [v[q] for v in judges.values()]
        h = sum(p == o for p in picks)
        hits += h
        n_real += len(picks)
        per_q[q]["hit"], per_q[q]["n"] = h, len(picks)
        for p in picks:
            if p != o:
                per_q[q]["pick"][key[q]["labels"][p]] = per_q[q]["pick"].get(key[q]["labels"][p], 0) + 1
        for j, v in judges.items():
            per_j[j][1] += 1
            per_j[j][0] += int(v[q] == o)
        other = ", ".join(f"{k} {c}" for k, c in sorted(per_q[q]["pick"].items())) or "—"
        print(f"{q:<5}{key[q]['scene']:<5}{o:>7}{h:>6}{len(picks):>4}   {other}")

    rate = hits / n_real
    p = binom_two_sided(hits, n_real, 1 / 3)
    print(f"\n【真题】命中 {hits}/{n_real} = {rate:.1%}（随机 33.3%）｜精确二项 p = {p:.4f}")
    wil = (rate,)
    se = (rate * (1 - rate) / n_real) ** 0.5
    print(f"        95%CI 约 {max(0, rate - 1.96 * se):.1%} – {min(1, rate + 1.96 * se):.1%}")

    print(f"\n【分判者】" + "  ".join(f"{j}:{a}/{b}" for j, (a, b) in per_j.items()))
    agree = list(itertools.combinations(judges, 2))
    ks = [kappa([judges[a][q] for q in real], [judges[b][q] for q in real]) for a, b in agree]
    print(f"【判者间一致性】真题上两两 Cohen's κ 平均 = {sum(ks) / len(ks):+.3f}（{len(ks)} 对）")

    print(f"\n【控制题（三份全是机器，无原件）】")
    for q in ctrl:
        picks = [v[q] for v in judges.values()]
        cnt = {}
        for p_ in picks:
            cnt[key[q]["labels"][p_]] = cnt.get(key[q]["labels"][p_], 0) + 1
        top = max(cnt.values()) / len(picks)
        print(f"  {q} 场景 {key[q]['scene']}：{cnt}｜最高票占比 {top:.0%}")
    ctrl_agree = []
    for q in ctrl:
        picks = [v[q] for v in judges.values()]
        ctrl_agree.append(max(picks.count(x) for x in set(picks)) / len(picks))
    print(f"  控制题平均最高票占比 {sum(ctrl_agree) / len(ctrl_agree):.0%}"
          f"（若无原件线索，随机下期望约 {max(1 / 3, 1 / len(judges) * 1):.0%}–{3 / len(judges):.0%}）")

    out = {"judges": len(judges), "real_hits": hits, "real_n": n_real, "rate": round(rate, 4),
           "p_vs_one_third": round(p, 4), "per_question": per_q,
           "kappa_real": round(sum(ks) / len(ks), 3), "control_agreement": ctrl_agree}
    (RES / f"triplet_{tag}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                            encoding="utf-8")
    print(f"\n写入 {RES / f'triplet_{tag}.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
