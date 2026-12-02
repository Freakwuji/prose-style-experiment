# -*- coding: utf-8 -*-
"""R14 工具实现：把「臂 vs 刘慈欣语料」做成连续向量距离（本地，零 API）。

空间：字符 2–3 gram TF-IDF（sklearn），在刘慈欣 50 篇合集上拟合，L2 归一化。
参照：**按篇质心**（避免长篇主导），距离 = 1 − cos(样本, 参照质心)。
真人摘录做**留一法**（把它所属那一篇从参照里剔除，避免泄漏）——出处用归一化子串匹配定位。

两步：
  1. `--calib`：校准——真品（留一）距离是否显著小于伪作？不校准就不许入判据。
  2. `--arms` ：臂比较——新臂是否比旧臂更近？（连续效应量 + 配对 bootstrap）
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np  # noqa: E402
from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from split_liucixin import SRC, split_works  # noqa: E402

OUT = ROOT / "results" / "embdist_r37.json"
EX27 = ROOT / "results" / "excerpts_r27b"
EX28 = ROOT / "results" / "excerpts_r28"


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s)


def load_corpus():
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    works = [w for w in works if len(w["body"]) > 400]
    return works


def find_work(works, text: str) -> int | None:
    """归一化子串匹配，定位真人摘录出自哪一篇（留一法用）。"""
    key = norm(text)[:60]
    if len(key) < 20:
        return None
    for i, w in enumerate(works):
        if key in norm(w["body"]):
            return i
    key = norm(text)[:40]
    for i, w in enumerate(works):
        if key in norm(w["body"]):
            return i
    return None


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.exists() else ""


def build_space(works):
    vec = TfidfVectorizer(analyzer="char", ngram_range=(2, 3), min_df=2,
                          max_features=200_000, sublinear_tf=True)
    X = vec.fit_transform([w["body"] for w in works])          # 50 × V，行已 L2 归一化
    return vec, np.asarray(X.todense())


def dist_to_ref(vec, W, text: str, drop: int | None = None) -> float:
    x = vec.transform([text])[0]
    if x.nnz == 0:
        return 1.0
    xv = np.asarray(x.todense()).ravel()
    xv /= (np.linalg.norm(xv) or 1)
    idx = [i for i in range(W.shape[0]) if i != drop]
    ref = W[idx].mean(axis=0)
    ref /= (np.linalg.norm(ref) or 1)
    return float(1 - xv @ ref)


def boot_ci(xs: list[float], n: int = 4000, seed: int = 7) -> tuple[float, float]:
    r = random.Random(seed)
    ms = sorted(sum(r.choice(xs) for _ in xs) / len(xs) for _ in range(n))
    return ms[int(.025 * n)], ms[int(.975 * n)]


def calib() -> int:
    works = load_corpus()
    vec, W = build_space(works)
    print(f"语料 {len(works)} 篇；特征 {W.shape[1]}")
    real, prov = [], []
    for qn in range(1, 13):
        for idx in ("0", "1"):
            t = read(EX27 / f"r27b_q{qn:02d}_{idx}.md")
            if not t:
                continue
            w = find_work(works, t)
            prov.append((f"q{qn:02d}_{idx}", None if w is None else works[w]["title"]))
            real.append(dist_to_ref(vec, W, t, drop=w))
    fake = [dist_to_ref(vec, W, read(EX27 / f"r27b_q{qn:02d}_3.md")) for qn in range(1, 13)]
    fake = [d for d in fake if d < 1.0]
    print(f"真人 n={len(real)}（留一法，出处已定位 {sum(1 for _, t in prov if t)} 篇）")
    print(f"  中位 {np.median(real):.4f}  [{min(real):.4f}, {max(real):.4f}]")
    print(f"伪作 r27·t n={len(fake)}  中位 {np.median(fake):.4f}  [{min(fake):.4f}, {max(fake):.4f}]")
    # 分离度：真 vs 伪 的 AUC（越高越好）
    wins = sum(1 for a in real for b in fake if a < b) + .5 * sum(1 for a in real for b in fake if a == b)
    auc = wins / (len(real) * len(fake))
    print(f"分离度 AUC(真<伪) = {auc:.4f}")
    lo, hi = boot_ci(real)
    print(f"真人中位 95% bootstrap CI ≈ [{lo:.4f}, {hi:.4f}]")
    OUT.write_text(json.dumps({"calib": {"real": real, "fake": fake, "auc": auc,
                                        "provenance": prov}},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    verdict = "工具可用（真人明显更近）" if auc >= .95 else "工具不可用（分离不足）"
    print(f"\n校准判定：{verdict}")
    return 0


def arms() -> int:
    works = load_corpus()
    vec, W = build_space(works)
    rows = {}
    for name, files in (
        ("c", [EX27 / f"r27b_q{i:02d}_2.md" for i in range(1, 13)]),
        ("t", [EX27 / f"r27b_q{i:02d}_3.md" for i in range(1, 13)]),
        ("d", [EX28 / f"r28_d{i:02d}_0.md" for i in range(1, 7)]),
        ("q", [EX28 / f"r28_q{i:02d}_0.md" for i in range(1, 7)]),
    ):
        rows[name] = [dist_to_ref(vec, W, read(p)) for p in files if p.exists()]
    print("各臂到刘慈欣语料的距离（越小越近）：")
    for k, v in rows.items():
        if v:
            print(f"  {k:>2}  n={len(v):>2}  中位 {np.median(v):.4f}  均值 {sum(v)/len(v):.4f}")
    diffs = [b - a for a, b in zip(rows["c"], rows["t"])]
    m = sum(diffs) / len(diffs)
    lo, hi = boot_ci(diffs)
    print(f"\n配对（c − t）距离差：均值 {m:+.4f}  95% CI [{lo:+.4f}, {hi:+.4f}]")
    print(f"  t 更近的题数：{sum(1 for d in diffs if d > 0)}/{len(diffs)}")
    print(f"\n配对（d − q）距离差：均值 {sum(b-a for a,b in zip(rows['d'],rows['q']))/len(rows['d']):+.4f}"
          "（不同臂集合，仅参考）")
    json.dump({"arms": rows, "c_minus_t": diffs}, open(OUT, "a", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--calib", action="store_true")
    ap.add_argument("--arms", action="store_true")
    a = ap.parse_args()
    if a.calib:
        return calib()
    if a.arms:
        return arms()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
