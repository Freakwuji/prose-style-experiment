# -*- coding: utf-8 -*-
"""辅助侧 R191：分布签名定位——R101 落在哪位作者的邻域？（零判者调用）

已失败的特征族：18 项内容特征（篇章层面 §31、作者层面 §40）。本轮换族：**字二元组分布**。
做法：
  1. 四位作者各取 100 个 800 字窗口；全语料取 top-3000 字二元组为词表；
  2. 窗口向量 L2 归一化，作者质心 = 窗口均值再归一化；
  3. 先算 4×4 基线矩阵（每位作者窗口对本/他作者质心的平均相似度）——这是「正常跨作者相似度」；
  4. 再把 R101 / r145 / r109 / N4 / 真人 r6 四篇投影进去，看各自最近邻作者与相似度水平。

判读：
  R101 的最近邻若是刘（且高于基线）⇒ 「H 帧偏爱 R101」与「R101 最像刘」并存；
  R101 对四位作者都显著低于基线 ⇒ R101 是一个**新分布**（不属于作者群任何一点）。
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from aux_r160 import CJK  # noqa: E402

CAP, WIN, TOPK = 100, 800, 3000
SRC = {
    "刘": ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt",
    "何": ROOT / "作品" / "何夕科幻小说合集（TXT）",
    "王": ROOT / "作品" / "_H带外部" / "王晋康",
    "韩": ROOT / "作品" / "韩松",
}
TEXTS = {
    "R101-s1": ROOT / "results/samples_r97/s1n12.md",
    "R101-s2": ROOT / "results/samples_r97/s2n12.md",
    "r145-1": ROOT / "results/samples_r145/qwen38flash_1.md",
    "r145-2": ROOT / "results/samples_r145/qwen38flash_2.md",
    "r109-1": ROOT / "results/samples_r109/base_1.md",
    "r109-2": ROOT / "results/samples_r109/base_2.md",
    "N4-s1": ROOT / "results/eval_texts_h6/n4_s1.md",
    "N4-s2": ROOT / "results/eval_texts_h6/n4_s2.md",
    **{f"真人-s{i}": ROOT / f"evals/blind/r6/src/s{i}.txt" for i in range(1, 5)},
}


def read_any(p: Path) -> str:
    for enc in ("utf-8", "gbk", "gb18030"):
        try:
            t = p.read_text(encoding=enc)
            if len(CJK.findall(t)) > 100:
                return t
        except Exception:
            continue
    return p.read_text(encoding="utf-8", errors="ignore")


def windows(a: str) -> list[str]:
    files = sorted(SRC[a].rglob("*.txt")) if SRC[a].is_dir() else [SRC[a]]
    out = []
    for f in files:
        s = "".join(p for p in re.split(r"\n+", read_any(f)) if p.strip())
        for i in range(0, len(s) - WIN, WIN // 2):
            seg = s[i:i + WIN]
            if len(CJK.findall(seg)) >= 700:
                out.append(seg)
                if len(out) >= CAP:
                    return out
    return out


def bigrams(t: str) -> list[str]:
    hz = "".join(CJK.findall(t))
    return [hz[i:i + 2] for i in range(len(hz) - 1)]


def vec(bg: list[str], vocab: dict) -> np.ndarray:
    v = np.zeros(len(vocab), dtype=np.float32)
    for b in bg:
        j = vocab.get(b)
        if j is not None:
            v[j] += 1.0
    n = np.linalg.norm(v)
    return v / n if n else v


def main() -> None:
    W = {a: windows(a) for a in SRC}
    for a, ws in W.items():
        print(f"{a}: {len(ws)} 窗口")
    allbg = [bigrams(w) for a in W for w in W[a]]
    cnt = Counter(b for bg in allbg for b in bg)
    vocab = {b: i for i, (b, _) in enumerate(cnt.most_common(TOPK))}
    print(f"词表 top-{TOPK}（覆盖率 {sum(c for _, c in cnt.most_common(TOPK)) / sum(cnt.values()):.1%}）")

    V, idx = {}, 0
    for a in W:
        n = len(W[a])
        V[a] = np.array([vec(allbg[i], vocab) for i in range(idx, idx + n)])
        idx += n
    C = {a: V[a].mean(0) for a in W}
    for a in C:
        C[a] = C[a] / np.linalg.norm(C[a])

    names = list(W)
    Gall = np.mean([C[a] for a in names], axis=0)
    Gall = Gall / np.linalg.norm(Gall)
    print("\n=== 基线：作者窗口 → 作者质心 平均余弦（对角线=本作者）===")
    print(f"{'窗口来源':8s} " + " ".join(f"{d:>7s}" for d in names))
    for a in names:
        sims = [float((V[a] @ C[d]).mean()) for d in names]
        print(f"{a:8s} " + " ".join(f"{s:7.3f}" for s in sims))
    base_own = {a: float((V[a] @ C[a]).mean()) for a in names}
    base_cross = {}
    for a in names:
        base_cross[a] = float(np.mean([(V[a] @ C[d]).mean() for d in names if d != a]))

    print("\n=== 投影：各文本 → 作者质心 ===")
    print(f"{'文本':10s} " + " ".join(f"{d:>7s}" for d in names) + "   全局    最近邻  max   本作者基线")
    out = {}
    for k, p in TEXTS.items():
        if not p.exists():
            continue
        v = vec(bigrams(p.read_text(encoding="utf-8")), vocab)
        sims = {d: float(v @ C[d]) for d in names}
        best = max(sims, key=sims.get)
        sims["全局"] = float(v @ Gall)
        out[k] = {"sims": sims, "best": best}
        tag = f"{best:6s} {sims[best]:6.3f}  {base_own[best]:6.3f}"
        print(f"{k:10s} " + " ".join(f"{sims[d]:7.3f}" for d in names) + f" {sims['全局']:7.3f}   {tag}")

    print("\n=== 判读 ===")
    for k in ("R101-s1", "R101-s2", "r145-1", "r109-1", "N4-s1", "真人-s1", "真人-s2"):
        if k not in out:
            continue
        s = out[k]
        best = s["best"]
        ratio = s["sims"][best] / base_own[best]
        print(f"  {k:9s} 最近邻 {best}，相似度 {s['sims'][best]:.3f} = 本作者基线的 {ratio:.2f}×")
    (ROOT / "results" / "aux_dist_signature.json").write_text(json.dumps(
        {"base_own": base_own, "base_cross": base_cross, "texts": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/aux_dist_signature.json")


if __name__ == "__main__":
    main()
