# -*- coding: utf-8 -*-
"""R54：去数字消融 —— 把 r44 文本里的数字/编号替换为"若干"，再与 t 对比。

对照三组（均双侧，L 问句）：
  A) r44原 vs t        （基准，应 ≈84%，复现 R43/R48）
  B) r44去数字 vs t     （若胜率显著下降 ⇒ "具体数字/事实"是判者看重的线索）
  C) r44原 vs r44去数字 （判者能否察觉数字被抹掉）

R55（零 API）：表层特征与胜率的相关 —— 统计各臂的数字密度、句长离散度、段长离散度。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
import program_r53 as P  # noqa: E402
from scipy.stats import binomtest, spearmanr  # noqa: E402

NUM = re.compile(r"[0-9]+|[０-９]+")


def strip_num(t: str) -> str:
    return NUM.sub("若干", t)


def run_custom(doc, rnd: str, pairs, left_fn, right_fn, label: str):
    for key, lt, rt in pairs:
        left, right = left_fn(lt), right_fn(rt)
        for order in ("AB", "BA"):
            k = f"{key}|{order}"
            if P.get(doc, rnd, k) is not None:
                continue
            a, b = (left, right) if order == "AB" else (right, left)
            P.put(doc, rnd, k, {"pick": P.letter(P.ask(f"{P.FRAMES['L']}\n\n【A】\n{a}\n\n【B】\n{b}")),
                                "left_is_A": order == "AB"})
            P.time.sleep(1.2)
    aw = an = bw = bn = 0
    for k, v in doc["data"].get(rnd, {}).items():
        if not isinstance(v, dict) or v.get("pick") not in ("A", "B"):
            continue
        won = (v["pick"] == "A") if v["left_is_A"] else (v["pick"] == "B")
        if v["left_is_A"]:
            an += 1; aw += won
        else:
            bn += 1; bw += won
    n = an + bn
    est = (((aw / an) if an else 0) + ((bw / bn) if bn else 0)) / ((bool(an) + bool(bn)) or 1)
    kk = int(round(est * n))
    p = binomtest(kk, n, .5, alternative="greater").pvalue if n else 1.0
    print(f"  {label}: A位 {aw}/{an}  B位 {bw}/{bn}  {est:.1%}  n={n}  p={p:.4f}")
    return est


def r54(doc):
    pairs = P.build_pairs(P.r44_files(), P.tfiles(), n_per=2, limit=16)
    print("\n=== R54 去数字消融（左臂=被处理过的 r44）===")
    a = run_custom(doc, "R54", pairs, lambda s: s, lambda s: s, "A) r44原 vs t")
    b = run_custom(doc, "R54B", pairs, strip_num, lambda s: s, "B) r44去数字 vs t")
    pairs2 = [(k, lt, strip_num(lt)) for k, lt, _ in pairs]
    c = run_custom(doc, "R54C", pairs2, lambda s: s, lambda s: s, "C) r44原 vs r44去数字")
    print(f"  结论：原 {a:.1%} → 去数字 {b:.1%}（变化 {b-a:+.1%}）；判者察觉数字被抹 {(c):.1%}")


def feats(t: str) -> dict:
    ss = [s for s in G.SENT.split(t) if s.strip()]
    lens = [len(G.CJK.findall(s)) for s in ss] or [0]
    paras = [p for p in re.split(r"\n+", t.strip()) if p.strip()]
    plens = [len(G.CJK.findall(p)) for p in paras] or [0]
    mean = sum(lens) / len(lens)
    sd = (sum((x - mean) ** 2 for x in lens) / len(lens)) ** .5
    pmean = sum(plens) / len(plens)
    psd = (sum((x - pmean) ** 2 for x in plens) / len(plens)) ** .5
    return {"数字密度": len(NUM.findall(t)) / max(len(G.CJK.findall(t)), 1) * 100,
            "句长SD": sd, "句长均值": mean, "段长SD": psd, "段数": len(paras),
            "汉字数": len(G.CJK.findall(t))}


def r55(doc):
    print("\n=== R55 表层特征（每 480 字窗口平均）===")
    groups = {
        "real": P.real_files(), "r44": P.r44_files(), "t": P.tfiles(),
        "c": P.cfiles(), "d": [P.S27 / f"s{i}d.md" for i in range(1, 7) if (P.S27 / f"s{i}d.md").exists()],
    }
    rows = {}
    for name, files in groups.items():
        acc = {}
        for f in files[:11]:
            w = P.windows(f.read_text(encoding="utf-8"), 1)
            if not w:
                continue
            for k, v in feats(w[0]).items():
                acc.setdefault(k, []).append(v)
        if not acc:
            continue
        avg = {k: sum(v) / len(v) for k, v in acc.items()}
        rows[name] = avg
        print(f"  {name:<5} n={len(acc['汉字数']):>2}  数字密度 {avg['数字密度']:.2f}  "
              f"句长SD {avg['句长SD']:.1f}  段长SD {avg['段长SD']:.1f}  段数 {avg['段数']:.1f}")
    # 与已知胜率的关系
    wins = {"r44 vs t": .844, "r44 vs c": .938, "real vs r44": .958, "real vs t": .917}
    print("\n  已知 2AFC（L 问句）胜率：", wins)


if __name__ == "__main__":
    rounds = sys.argv[1:] or ["R54", "R55"]
    doc = P.load()
    for r in rounds:
        fn = {"R54": r54, "R55": r55}.get(r)
        if fn:
            fn(doc)
