# -*- coding: utf-8 -*-
"""R15（工具工程）：五种「到刘慈欣语料」的距离定义，用 AUC 选可行的那个。

背景：R14 的 M1（字符 2–3gram TF-IDF 余弦到篇质心）校准失败，AUC=0.656。
本轮并列测 5 种定义，**校准口径统一**：真人摘录留一法（剔除其所属篇）+ 伪作 r27·t，
AUC(真<伪) ≥ 0.95 才可用；≥0.98 才推荐入判据。

M1 字符 2–3gram TF-IDF 余弦 → 篇质心（R14 基线）
M2 字符 2gram，binary TF-IDF，只保留中频 gram（出现在 5–80% 的篇里）
M3 虚词/标点画像（R9 指标），对 50 篇分布做 z 分数，距离 = 平均 |z|
M4 篇章内 gram 频率画像：取跨篇方差最大的 top-300 个 2gram，L1 归一化后欧氏距离
M5 M3 + 13 轴（code/metrics.py）合并画像，z 距离欧氏

用法：python code/instr_r38.py [--only M2,M4]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np  # noqa: E402
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer  # noqa: E402
from split_liucixin import SRC, split_works  # noqa: E402
from metrics import metrics as zm  # noqa: E402

OUT = ROOT / "results" / "instr_r38.json"
EX27 = ROOT / "results" / "excerpts_r27b"
FUNC = "的了着是也而但就又再还只把被从对向于与及以为之其这那他她它我你们"
CJK = re.compile(r"[\u4e00-\u9fff]")


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s)


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.exists() else ""


def load_corpus():
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    return [w for w in works if len(w["body"]) > 400]


def find_work(works, text: str) -> int | None:
    for n in (60, 40, 28):
        key = norm(text)[:n]
        if len(key) < 20:
            continue
        for i, w in enumerate(works):
            if key in norm(w["body"]):
                return i
    return None


def samples():
    real = [(f"q{qn:02d}_{idx}", read(EX27 / f"r27b_q{qn:02d}_{idx}.md"))
            for qn in range(1, 13) for idx in ("0", "1")]
    real = [(k, t) for k, t in real if t]
    fake = [(f"q{qn:02d}", read(EX27 / f"r27b_q{qn:02d}_3.md")) for qn in range(1, 13)]
    fake = [(k, t) for k, t in fake if t]
    return real, fake


def auc(real_d, fake_d):
    w = sum(1 for a in real_d for b in fake_d if a < b) + .5 * sum(1 for a in real_d for b in fake_d if a == b)
    return w / (len(real_d) * len(fake_d))


def l2(x):
    n = np.linalg.norm(x)
    return x / n if n else x


# ---------- M1 ----------
def m1(works, real, fake):
    vec = TfidfVectorizer(analyzer="char", ngram_range=(2, 3), min_df=2,
                          max_features=200_000, sublinear_tf=True)
    W = np.asarray(vec.fit_transform([w["body"] for w in works]).todense())

    def dist(t, drop=None):
        x = np.asarray(vec.transform([t]).todense()).ravel()
        if not x.any():
            return 1.0
        x = l2(x)
        idx = [i for i in range(len(W)) if i != drop]
        return float(1 - x @ l2(W[idx].mean(axis=0)))
    return dist


# ---------- M2 ----------
def m2(works, real, fake):
    vec = TfidfVectorizer(analyzer="char", ngram_range=(2, 2), binary=True,
                          min_df=5, max_df=.8, max_features=200_000)
    W = np.asarray(vec.fit_transform([w["body"] for w in works]).todense())

    def dist(t, drop=None):
        x = np.asarray(vec.transform([t]).todense()).ravel()
        if not x.any():
            return 1.0
        x = l2(x)
        idx = [i for i in range(len(W)) if i != drop]
        return float(1 - x @ l2(W[idx].mean(axis=0)))
    return dist


# ---------- M3 / M5 ----------
def profile_feats(t: str) -> list[float]:
    n = max(len(CJK.findall(t)), 1)
    nsent = max(len([s for s in re.split(r"[。！？…]+", t) if s.strip()]), 1)
    p = [100 * sum(t.count(c) for c in FUNC) / n,
         t.count("，") / nsent, t.count("。") / nsent,
         t.count("，") / max(t.count("。"), 1),
         1000 * t.count("，") / n, 1000 * t.count("。") / n,
         1000 * t.count("？") / n, 1000 * t.count("！") / n,
         1000 * t.count("、") / n, 1000 * t.count("—") / n,
         1000 * t.count("…") / n, 1000 * t.count("：") / n]
    return p


def m3(works, real, fake, extra=False):
    def feats(t):
        f = profile_feats(t)
        if extra:
            m = zm(t)
            f = f + [float(m.get(k, 0) or 0) for k in sorted(m)]
        return f
    Wf = np.array([feats(w["body"]) for w in works], dtype=float)
    mu, sd = Wf.mean(axis=0), Wf.std(axis=0) + 1e-9

    def dist(t, drop=None):
        z = np.abs((np.array(feats(t)) - mu) / sd)
        if drop is not None:
            mu2 = np.delete(Wf, drop, axis=0).mean(axis=0)
            sd2 = np.delete(Wf, drop, axis=0).std(axis=0) + 1e-9
            z = np.abs((np.array(feats(t)) - mu2) / sd2)
        return float(z.mean())
    return dist


# ---------- M4 ----------
def m4(works, real, fake):
    cv = CountVectorizer(analyzer="char", ngram_range=(2, 2), min_df=5, max_df=.8)
    C = np.asarray(cv.fit_transform([w["body"] for w in works]).todense(), dtype=float)
    R = C / np.maximum(C.sum(axis=1, keepdims=True), 1)
    var = R.var(axis=0)
    keep = np.argsort(-var)[:300]
    Rk = R[:, keep]

    def dist(t, drop=None):
        c = np.asarray(cv.transform([t]).todense()).ravel().astype(float)[keep]
        s = c.sum()
        if s == 0:
            return 1.0
        c = c / s
        idx = [i for i in range(len(Rk)) if i != drop]
        return float(np.linalg.norm(c - Rk[idx].mean(axis=0)))
    return dist


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    works = load_corpus()
    real, fake = samples()
    prov = {k: find_work(works, t) for k, t in real}
    print(f"语料 {len(works)} 篇；真人 {len(real)}（出处定位 {sum(1 for v in prov.values() if v is not None)}）；伪作 {len(fake)}\n")
    makers = {"M1": m1, "M2": m2, "M3": m3, "M4": m4, "M5": lambda w, r, f: m3(w, r, f, extra=True)}
    todo = [m.strip() for m in a.only.split(",") if m.strip()] or list(makers)
    res = {}
    print(f"{'定义':<6}{'真人中位':>10}{'伪作中位':>10}{'AUC':>8}{'判':>6}")
    for name in todo:
        dist = makers[name](works, real, fake)
        rd = [dist(t, drop=prov[k]) for k, t in real]
        fd = [dist(t) for k, t in fake]
        ar = auc(rd, fd)
        res[name] = {"real": rd, "fake": fd, "auc": ar}
        flag = "可用" if ar >= .98 else ("边缘" if ar >= .95 else "不可用")
        print(f"{name:<6}{np.median(rd):>10.4f}{np.median(fd):>10.4f}{ar:>8.4f}{flag:>6}")
    OUT.write_text(json.dumps({"auc": {k: v["auc"] for k, v in res.items()}, "detail": res},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    best = max(res.items(), key=lambda kv: kv[1]["auc"])
    print(f"\n最佳：{best[0]}  AUC={best[1]['auc']:.4f}  → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
