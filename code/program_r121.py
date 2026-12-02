# -*- coding: utf-8 -*-
"""R121（零 API）：判者偏好能否被"刘风格距离"预测？

做法：复用 R109/R117 已有的判定记录，对每一次比较算出两侧文本的风格距离（越小越像刘慈欣），
      检验"判者选中的那一侧是否就是距离更小的一侧"。
距离维度：句长均值、句长SD、长句%、引号密度、段数（对真人刘的标准分后取欧氏距离）。

若准确率显著高于 50% ⇒ 可用零成本代理替代部分判定；
若 ≈50% ⇒ L 测的是风格距离之外的东西。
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
from program_r83 import LIU  # noqa: E402
from scipy.stats import binomtest  # noqa: E402

S109 = ROOT / "results" / "samples_r109"
S117 = ROOT / "results" / "samples_r117"

DIMS = ["句长", "句长SD", "长句%", "引号", "段数"]


def feats(t: str) -> dict:
    parts = [s for s in re.split(r"(?<=[。！？…])", t) if s.strip()]
    L = [len(re.sub(r"\s", "", s)) for s in parts]
    paras = [x for x in re.split(r"\n+", t) if x.strip()]
    return {
        "句长": st.mean(L) if L else 0,
        "句长SD": st.pstdev(L) if len(L) > 1 else 0,
        "长句%": sum(1 for x in L if x > 45) / len(L) * 100 if L else 0,
        "引号": (t.count("「") + t.count("“") + t.count("『")) / max(len(t), 1) * 100,
        "段数": len(paras),
    }


def reference() -> tuple[dict, dict]:
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    wins = [raw[i * 1500:i * 1500 + 1400] for i in range(150)]
    rows = [feats(w) for w in wins]
    mu = {d: st.mean(r[d] for r in rows) for d in DIMS}
    sd = {d: st.pstdev(r[d] for r in rows) or 1 for d in DIMS}
    return mu, sd


def dist(t: str, mu, sd) -> float:
    f = feats(t)
    return sum(((f[d] - mu[d]) / sd[d]) ** 2 for d in DIMS) ** 0.5


def main():
    mu, sd = reference()
    print("  真人刘参考：", {d: round(mu[d], 2) for d in DIMS})
    doc = P.load()

    texts = {}
    for arm in ("base", "une", "quota"):
        texts[arm] = [p.read_text(encoding="utf-8") for p in sorted(S109.glob(f"{arm}_*.md"))]
    for arm in ("fs",):
        texts[arm] = [p.read_text(encoding="utf-8") for p in sorted(S117.glob(f"{arm}_*.md"))]

    # 每篇的距离，用于展示
    for arm, ts in texts.items():
        ds = [dist(t, mu, sd) for t in ts]
        print(f"  {arm:<6} n={len(ts)} 平均距离 {st.mean(ds):.2f}")

    # 解析已有判定
    total = agree = 0
    detail = {}
    for rnd, pairs in (("R109", {"base_une": ("base", "une"), "base_quota": ("base", "quota"),
                                 "une_quota": ("une", "quota")}),
                       ("R117", {"baseVfs": ("base", "fs")})):
        for k, v in doc["data"].get(rnd, {}).items():
            if not isinstance(v, dict) or v.get("pick") not in ("A", "B"):
                continue
            parts = k.split("|")
            if len(parts) != 4:
                continue
            tag, i, order, _rep = parts
            if tag not in pairs:
                continue
            left_arm, right_arm = pairs[tag]
            i = int(i)
            if i >= len(texts[left_arm]) or i >= len(texts[right_arm]):
                continue
            left = texts[left_arm][i]
            right = texts[right_arm][i]
            pick_left = (v["pick"] == "A") if order == "AB" else (v["pick"] == "B")
            winner = left if pick_left else right
            loser = right if pick_left else left
            dw, dl = dist(winner, mu, sd), dist(loser, mu, sd)
            total += 1
            agree += 1 if dw < dl else 0
            e = detail.setdefault(rnd, [0, 0])
            e[0] += 1
            e[1] += 1 if dw < dl else 0

    if total:
        p = binomtest(agree, total, 0.5).pvalue
        print(f"\n  判者选择 = 距离更小侧：{agree}/{total} = {agree/total:.1%}（二项 p={p:.4f}）")
        for rnd, (n, a) in detail.items():
            print(f"    {rnd}: {a}/{n} = {a/n:.1%}")
        print("  判读：显著>50% ⇒ 距离可作廉价代理；≈50% ⇒ L 测的是距离之外的维度")
    else:
        print("  没有可用的判定记录")


if __name__ == "__main__":
    main()
