# -*- coding: utf-8 -*-
"""辅助侧 R181：判者在 L 帧偏爱的「语域」是什么？（离线特征差，零判者调用）

§30 给出的判者排序：r145 ≫ 真人 ≈ R101 ≫ r109 ？ N4。
本轮把这条排序当作「目标序」，在 18 个客观特征上算各组均值与 Spearman 秩相关，筛出与之一致的候选。
⚠ 每组只有 2 篇（真人 4 篇），特征 18 个 ⇒ 纯假设筛选，高 spurious 风险，不得当结论。
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from aux_proxy_screen import feats, GROUPS, ROOT as PROXY_ROOT  # noqa: E402
from aux_defects import corpus_windows  # noqa: E402
from aux_r160 import CJK  # noqa: E402
from collections import Counter  # noqa: E402

# 判者序（L 帧）：r145 最高，真人=R101 并列，r109 次之，N4 最低
JUDGE = {
    "r145": [ROOT / "results/samples_r145" / f"qwen38flash_{i}.md" for i in (1, 2)],
    "real": GROUPS["human"],
    "r101": GROUPS["r101"],
    "r109": [ROOT / "results/samples_r109" / f"base_{i}.md" for i in (1, 2)],
    "n4": GROUPS["n4"],
}
RANK = {"r145": 4.0, "real": 3.0, "r101": 3.0, "r109": 2.0, "n4": 1.0}


def spearman(x: list[float], y: list[float]) -> float:
    def rk(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return r
    rx, ry = rk(x), rk(y)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else float("nan")


def main() -> None:
    src = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    hz = "".join(CJK.findall(src.read_text(encoding="utf-8", errors="replace")))
    bg = Counter(hz[i:i + 2] for i in range(len(hz) - 1))
    total, V = sum(bg.values()), len(bg)

    per = {}
    for g, files in JUDGE.items():
        rows = [feats(p.read_text(encoding="utf-8"), bg, total, V) for p in files if p.exists()]
        per[g] = {k: st.mean([r[k] for r in rows]) for k in rows[0]}
        print(f"{g:5s} n={len(rows)}  ok")

    names = list(per["r145"].keys())
    order = ["r145", "real", "r101", "r109", "n4"]
    print(f"\n{'指标':16s} " + " ".join(f"{g:>8s}" for g in order) + "   ρ(判者序)")
    res = []
    for k in names:
        vals = [per[g][k] for g in order]
        if any(isinstance(v, float) and math.isnan(v) for v in vals):
            continue
        rho = spearman(vals, [RANK[g] for g in order])
        res.append((k, rho, vals))
    res.sort(key=lambda t: -abs(t[1]))
    for k, rho, vals in res:
        print(f"{k:16s} " + " ".join(f"{v:8.3f}" for v in vals) + f"   {rho:+.2f}")
    strong = [(k, r) for k, r, _ in res if abs(r) >= 0.9]
    print(f"\n|ρ|≥0.9 的候选：{[k for k, _ in strong] or '无'}")
    (ROOT / "results" / "aux_register_diff.json").write_text(
        json.dumps({"groups": per, "spearman": {k: r for k, r, _ in res}}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("→ results/aux_register_diff.json（2 篇/组，仅假设筛选）")


if __name__ == "__main__":
    main()
