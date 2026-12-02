# -*- coding: utf-8 -*-
"""R16（工具工程 v2）：M6–M8 距离定义 + **可靠性（噪声地板）**检验。

M6 = feats_v2（虚词/标点画像 + 13 轴 + 句长分布 + 二字组重复率）→ 鲁棒 z（中位/IQR）→ 平均|z| 到篇质心
M7 = 同上特征 → z 空间到**最近 3 篇**的距离（LOO）
M8 = feats_v2 + 跨篇方差 top-300 的 2gram 画像 → L1 归一化 → 平均|z|

可靠性：把每份样本劈成前后两半（各 ≈240 字），分别算距离，报 Pearson r 与
`sd(两半差)/中位距离`。**若半篇噪声 ≥ 臂间差，工具不能用于臂比较**（这是比 AUC 更要紧的一道门）。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np  # noqa: E402
from sklearn.feature_extraction.text import CountVectorizer  # noqa: E402
from instr_r38 import (CJK, EX27, FUNC, auc, find_work, load_corpus,  # noqa: E402
                       read, samples)
from metrics import metrics as zm  # noqa: E402

OUT = ROOT / "results" / "instr_r39.json"


def sent_stats(t: str) -> list[float]:
    lens = sorted(len(CJK.findall(s)) for s in re.split(r"[。！？…]+", t) if s.strip())
    if not lens:
        return [0, 0, 0, 0]
    q = lambda k: lens[min(int(len(lens) * k), len(lens) - 1)]
    return [q(.10), q(.50), q(.90), q(.75) - q(.25)]


def bigram_rep(t: str) -> float:
    c = "".join(CJK.findall(t))
    bg = [c[i:i + 2] for i in range(len(c) - 1)]
    return len(bg) / max(len(set(bg)), 1) if bg else 0.0


def feats_v2(t: str) -> list[float]:
    m = zm(t)
    return ([float(x) for x in profile_base(t)] + sent_stats(t) + [bigram_rep(t)]
            + [float(m.get(k, 0) or 0) for k in sorted(m)])


def profile_base(t: str) -> list[float]:
    n = max(len(CJK.findall(t)), 1)
    ns = max(len([s for s in re.split(r"[。！？…]+", t) if s.strip()]), 1)
    return [100 * sum(t.count(c) for c in FUNC) / n,
            t.count("，") / ns, t.count("。") / ns,
            t.count("，") / max(t.count("。"), 1),
            1000 * t.count("，") / n, 1000 * t.count("。") / n,
            1000 * t.count("？") / n, 1000 * t.count("！") / n,
            1000 * t.count("、") / n, 1000 * t.count("—") / n,
            1000 * t.count("…") / n, 1000 * t.count("：") / n]


def robust_z(Wf: np.ndarray, x: np.ndarray, drop=None):
    idx = [i for i in range(len(Wf)) if i != drop]
    sub = Wf[idx]
    med = np.median(sub, axis=0)
    iqr = np.subtract(*np.percentile(sub, [75, 25], axis=0)) + 1e-9
    return np.abs((x - med) / iqr)


def make_m6(works):
    Wf = np.array([feats_v2(w["body"]) for w in works], dtype=float)

    def dist(t, drop=None):
        return float(robust_z(Wf, np.array(feats_v2(t)), drop).mean())
    return dist


def make_m7(works, k: int = 3):
    Wf = np.array([feats_v2(w["body"]) for w in works], dtype=float)
    med = np.median(Wf, axis=0)
    iqr = np.subtract(*np.percentile(Wf, [75, 25], axis=0)) + 1e-9
    Z = (Wf - med) / iqr

    def dist(t, drop=None):
        z = (np.array(feats_v2(t)) - med) / iqr
        idx = [i for i in range(len(Z)) if i != drop]
        d = np.linalg.norm(Z[idx] - z, axis=1)
        return float(np.sort(d)[:k].mean())
    return dist


def make_m8(works):
    cv = CountVectorizer(analyzer="char", ngram_range=(2, 2), min_df=5, max_df=.8)
    C = np.asarray(cv.fit_transform([w["body"] for w in works]).todense(), dtype=float)
    R = C / np.maximum(C.sum(axis=1, keepdims=True), 1)
    keep = np.argsort(-R.var(axis=0))[:300]
    Rk = R[:, keep]
    Wf = np.array([feats_v2(w["body"]) for w in works], dtype=float)
    med = np.median(Wf, axis=0)
    iqr = np.subtract(*np.percentile(Wf, [75, 25], axis=0)) + 1e-9

    def dist(t, drop=None):
        z1 = np.abs((np.array(feats_v2(t)) - med) / iqr).mean()
        c = np.asarray(cv.transform([t]).todense()).ravel().astype(float)[keep]
        s = c.sum()
        c = c / s if s else c
        idx = [i for i in range(len(Rk)) if i != drop]
        z2 = np.abs(c - Rk[idx].mean(axis=0)).mean()
        return float(z1 + z2)
    return dist


def half(t: str):
    m = list(CJK.finditer(t))
    if len(m) < 60:
        return t, t
    mid = len(m) // 2
    a = t[:m[mid].start()]
    b = t[m[mid].start():]
    return a, b


def reliability(dist, texts: list[tuple[str, str]]) -> dict:
    da, db = [], []
    for _, t in texts:
        a, b = half(t)
        da.append(dist(a))
        db.append(dist(b))
    da, db = np.array(da), np.array(db)
    r = float(np.corrcoef(da, db)[0, 1]) if da.std() > 0 and db.std() > 0 else 0.0
    return {"r_halves": r, "median": float(np.median((da + db) / 2)),
            "sd_half_diff": float(np.std(da - db))}


def main() -> int:
    works = load_corpus()
    real, fake = samples()
    prov = {k: find_work(works, t) for k, t in real}
    print(f"语料 {len(works)}；真人 {len(real)}；伪作 {len(fake)}\n")
    makers = {"M6": make_m6(works), "M7": make_m7(works), "M8": make_m8(works)}
    print(f"{'定义':<5}{'真人中位':>10}{'伪作中位':>10}{'AUC':>8}{'判':>6}{'半篇r':>8}{'半篇sd':>9}{'噪声比':>8}")
    res = {}
    for name, dist in makers.items():
        rd = [dist(t, drop=prov[k]) for k, t in real]
        fd = [dist(t) for k, t in fake]
        ar = auc(rd, fd)
        rel = reliability(dist, real + fake)
        noise_ratio = rel["sd_half_diff"] / max(rel["median"], 1e-9)
        res[name] = {"auc": ar, "median_real": float(np.median(rd)),
                     "median_fake": float(np.median(fd)), **rel,
                     "noise_ratio": noise_ratio,
                     "arm_gap_median": float(np.median(fd) - np.median(rd))}
        flag = "可用" if ar >= .98 else ("边缘" if ar >= .95 else "不可用")
        print(f"{name:<5}{np.median(rd):>10.4f}{np.median(fd):>10.4f}{ar:>8.4f}{flag:>6}"
              f"{rel['r_halves']:>8.3f}{rel['sd_half_diff']:>9.4f}{noise_ratio:>8.3f}")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    best = max(res.items(), key=lambda kv: (kv[1]["auc"], kv[1]["r_halves"]))
    gap = best[1]["arm_gap_median"]
    sd = best[1]["sd_half_diff"]
    print(f"\n最佳 {best[0]}：AUC={best[1]['auc']:.4f}  真伪中位差={gap:.4f}  半篇sd={sd:.4f}"
          f"  → 真伪差/噪声 = {gap/max(sd,1e-9):.2f}")
    print("可用于臂比较的前提：真伪差/噪声 ≥ 3 且 半篇 r ≥ 0.7")
    return 0


if __name__ == "__main__":
    sys.exit(main())
