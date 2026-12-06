# -*- coding: utf-8 -*-
"""B 线 P4（`plans/442`）：**跨场景迁移** —— 场景 1 上拟合的人机边界，用到场景 2/3/4 掉多少？零调用。

用法：python -X utf8 code/qa_p4_transfer.py
"""
from __future__ import annotations

import json
import random
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np            # noqa: E402
import qa_intra_incr as Q     # noqa: E402
import band_twoside as BS     # noqa: E402

SEED = 20261205
A9 = ["O3c", "O3", "S1", "C2", "C3", "C", "Bc", "ci", "len"]
IN = ["csent", "csd", "cfirst", "crep", "cexh"]
OUT = ROOT / "results" / "qa_p4_transfer.json"


def scene_machines(scene: int, cap: int = 150):
    base = ROOT / "results" / "pool_n19"
    files = []
    for d in sorted(base.glob("a_*")):
        if not d.is_dir():
            continue
        mp = next(iter(d.glob("*.meta.json")), None)
        if not mp:
            continue
        try:
            meta = json.loads(mp.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if [x for x in (meta.get("fill") or "").split(",") if x.strip()] != Q.E_FILL.split(","):
            continue
        files += [f for f in sorted(d.glob("s%dc*.md" % scene))
                  if ".skel" not in f.name and ".meta" not in f.name]
    if not files:
        return [], []
    k = max(1, len(files) // cap)
    picked = files[::k][:cap]
    return [f.parent.name for f in picked], [f.read_text(encoding="utf-8-sig") for f in picked]


def featurize(texts):
    out = []
    for t in texts:
        f = BS.feat(t)
        r = {k: f.get(k, 0.0) or 0.0 for k in A9}
        r.update(Q.intra(t))
        out.append(r)
    return out


def mat(rows, cols):
    return np.array([[r[c] for c in cols] for r in rows], float)


def train(X, y):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    w = Q.fit(Z, y)
    return (mu, sd, w)


def score(m, X):
    mu, sd, w = m
    Z = (X - mu) / sd
    return np.hstack([np.ones((len(Z), 1)), Z]) @ w


def main() -> int:
    print("载入人类窗口…")
    Hd = Q.human_docs(147)
    Hr = featurize(Hd)
    rng = random.Random(SEED)
    idx = list(range(len(Hr)))
    rng.shuffle(idx)
    half = len(idx) // 2
    H1 = [Hr[i] for i in idx[:half]]
    H2 = [Hr[i] for i in idx[half:]]
    print("人类 %d 段 ⇒ H1 %d / H2 %d" % (len(Hr), len(H1), len(H2)))

    S = {}
    for sc in (1, 2, 3, 4):
        arms, texts = scene_machines(sc)
        if len(texts) < 60:
            print("s%d 机器稿只有 %d 篇 ⇒ 跳过" % (sc, len(texts)))
            continue
        print("  s%d：%d 篇、%d 个臂" % (sc, len(texts), len(set(arms))))
        S[sc] = featurize(texts)
    if 1 not in S:
        print("场景 1 不足，退出")
        return 1

    res = {}
    for cols in (A9 + IN, [c for c in A9 + IN if c != "len"]):
        tag = "全特征" if len(cols) > 9 else "去 len"
        print("\n=== %s（%d 维）===" % (tag, len(cols)))
        base_m = S[1]
        print("%-4s %6s %8s %18s %8s %8s" % ("场景", "n_m", "同场景CV", "迁移AUC[95%CI]", "Δ", "判定"))
        for sc in sorted(S):
            M = S[sc]
            # 同场景 5 折 CV
            Xh = mat(Hr, cols)
            Xm = mat(M, cols)
            X = np.vstack([Xh, Xm])
            y = np.r_[np.ones(len(Xh)), np.zeros(len(Xm))]
            order = np.arange(len(y))
            random.Random(SEED).shuffle(order)
            folds = [order[i::5] for i in range(5)]
            aucs = []
            for i in range(5):
                te = folds[i]
                tr = np.array([j for j in order if j not in set(te)])
                m = train(X[tr], y[tr])
                aucs.append(Q.auc(score(m, X[te]), y[te]))
            same = st.mean(aucs)

            # 迁移：训练 H1 + 场景1（自评时折内），测试 H2 + 目标场景
            if sc == 1:
                tr_v, te_v = [], []
                for i in range(5):
                    te = folds[i]
                    tr = np.array([j for j in order if j not in set(te)])
                    mm = train(X[tr], y[tr])
                    te_v.append(Q.auc(score(mm, X[te]), y[te]))
                trans = st.mean(te_v)
                ci_lo = ci_hi = float("nan")
            else:
                Xtr = np.vstack([mat(H1, cols), mat(base_m, cols)])
                ytr = np.r_[np.ones(len(H1)), np.zeros(len(base_m))]
                mm = train(Xtr, ytr)
                Xte = np.vstack([mat(H2, cols), Xm])
                yte = np.r_[np.ones(len(H2)), np.zeros(len(Xm))]
                s = score(mm, Xte)
                trans = Q.auc(s, yte)
                bs = []
                rr = random.Random(SEED)
                for _ in range(2000):
                    pick = [rr.randrange(len(yte)) for _ in yte]
                    bs.append(Q.auc(s[pick], yte[pick]))
                bs.sort()
                ci_lo, ci_hi = bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs))]
            d = trans - same
            verdict = ("**J3 场景特定**" if d < -0.20 else
                       ("成立" if d >= -0.10 else "**可能有掉分**"))
            print("%-4s %6d %8.3f %8.3f[%.2f,%.2f] %8.3f %s"
                  % ("s%d" % sc, len(M), same, trans,
                     ci_lo if ci_lo == ci_lo else trans,
                     ci_hi if ci_hi == ci_hi else trans, d, verdict))
            res.setdefault(tag, {})["s%d" % sc] = {"same": same, "trans": trans,
                                                   "ci": [ci_lo, ci_hi], "d": d}

    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_p4_transfer.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
