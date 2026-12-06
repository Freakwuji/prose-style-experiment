# -*- coding: utf-8 -*-
"""B 线 P3（`plans/441`）：句内高阶特征在九轴之上的**增量 AUC**。零调用。

模型 A：9 轴（BS.feat 全部输出）→ L2 逻辑回归
模型 B：9 轴 + 5 个句内特征
评估：重复 5 折交叉验证 ×10 次划分（配对），报 AUC 与 ΔAUC 的 95%CI。

用法：python -X utf8 code/qa_intra_incr.py
"""
from __future__ import annotations

import json
import math
import random
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import numpy as np                 # noqa: E402
import cohesion as K               # noqa: E402
import band_twoside as BS          # noqa: E402
import h_band_lead as HB           # noqa: E402

SEED = 20261205
E_FILL = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
FRACS = [0.15, 0.30, 0.45, 0.60, 0.75]
WIN = 800
SENT_END = "。！？…"
SPLIT = re.compile(r"[，、；]")


def windows(t: str):
    L = len(t)
    out = []
    for f in FRACS:
        i = int(L * f)
        seg = t[i:i + int(WIN * 1.35)]
        cut = -1
        for j, ch in enumerate(seg):
            if ch in SENT_END:
                cut = j
            if len([c for c in seg[:j] if "\u4e00" <= c <= "\u9fff"]) >= WIN:
                break
        if cut < 0:
            continue
        seg = seg[:cut + 1]
        if len([c for c in seg if "\u4e00" <= c <= "\u9fff"]) >= 400:
            out.append(seg)
    return out


def intra(t: str) -> dict:
    sents = [s for s in K.split_sents(t) if len(K.hz(s)) >= 2]
    if not sents:
        return {"csent": 0.0, "csd": 0.0, "cfirst": 0.0, "crep": 0.0, "cexh": 0.0}
    n_clause, csd, cfirst, rep_hit, rep_tot, exh = [], [], [], 0, 0, 0
    for s in sents:
        cl = [c for c in SPLIT.split(s) if c.strip()]
        n_clause.append(len(cl))
        hz = [len(K.hz(c)) for c in cl]
        cfirst.append(hz[0] if hz else 0)
        csd.append(st.pstdev(hz) if len(hz) > 1 else 0.0)
        for a, b in zip(cl, cl[1:]):
            rep_tot += 1
            if a.strip() and b.strip() and a.strip()[0] == b.strip()[0]:
                rep_hit += 1
        exh += s.count("？") + s.count("！")
    hzi = max(1, len(K.hz(t)))
    return {"csent": st.mean(n_clause), "csd": st.mean(csd), "cfirst": st.mean(cfirst),
            "crep": rep_hit / rep_tot if rep_tot else 0.0, "cexh": 1000 * exh / hzi}


def human_docs(n: int):
    docs = []
    for nm, (mode, d) in HB.PEERS.items():
        works = HB.load_files(d) if mode == "files" else HB.load_sections(d)
        for stem, t in works[:10]:
            docs += windows(t)
    return docs[:n]


def machine_docs(n: int):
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
        if [x for x in (meta.get("fill") or "").split(",") if x.strip()] != E_FILL.split(","):
            continue
        files += [f for f in sorted(d.glob("s1c*.md"))
                  if ".skel" not in f.name and ".meta" not in f.name]
    k = max(1, len(files) // n)
    return [f.read_text(encoding="utf-8-sig") for f in files[::k][:n]]


def fit(X, y, l2=1.0, iters=40):
    n, p = X.shape
    Xb = np.hstack([np.ones((n, 1)), X])
    w = np.zeros(p + 1)
    for _ in range(iters):
        z = Xb @ w
        mu = 1 / (1 + np.exp(-np.clip(z, -30, 30)))
        W = np.clip(mu * (1 - mu), 1e-6, None)
        g = Xb.T @ (mu - y) + l2 * np.r_[0.0, w[1:]]
        H = Xb.T @ (Xb * W[:, None]) + l2 * np.diag(np.r_[0.0, np.ones(p)])
        step = np.linalg.solve(H, g)
        w -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return w


def auc(score, y):
    pos = score[y == 1]
    neg = score[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    order = np.argsort(np.r_[pos, neg])
    ranks = np.empty(len(order))
    ranks[order] = np.arange(1, len(order) + 1)
    r = ranks[:len(pos)].sum()
    return (r - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def main() -> int:
    print("载入人类窗口…")
    Hd = human_docs(150)
    print("载入机器稿…")
    Gd = machine_docs(150)
    print("人类 %d 段、机器 %d 篇" % (len(Hd), len(Gd)))

    rows = []
    for lab, docs in ((1.0, Hd), (0.0, Gd)):
        for t in docs:
            f = BS.feat(t)
            g = intra(t)
            r = {k: f.get(k, 0.0) for k in ("O3c", "O3", "S1", "C2", "C3", "C", "Bc", "ci", "len")}
            r.update(g)
            r["y"] = lab
            rows.append(r)
    print("特征算完：%d 行" % len(rows))

    A9 = ["O3c", "O3", "S1", "C2", "C3", "C", "Bc", "ci", "len"]
    IN = ["csent", "csd", "cfirst", "crep", "cexh"]
    Xa = np.array([[r[k] for k in A9] for r in rows], float)
    Xb = np.array([[r[k] for k in A9 + IN] for r in rows], float)
    y = np.array([r["y"] for r in rows], float)

    mu, sd = Xa.mean(0), Xa.std(0) + 1e-9
    Xa = (Xa - mu) / sd
    mu2, sd2 = Xb.mean(0), Xb.std(0) + 1e-9
    Xb = (Xb - mu2) / sd2

    def cv(X, reps=10):
        rng = random.Random(SEED)
        out = []
        for _ in range(reps):
            idx = list(range(len(y)))
            rng.shuffle(idx)
            folds = [idx[i::5] for i in range(5)]
            for i in range(5):
                te = folds[i]
                tr = [j for j in idx if j not in set(te)]
                w = fit(X[tr], y[tr])
                s = np.hstack([np.ones((len(te), 1)), X[te]]) @ w
                out.append(auc(s, y[te]))
        return out

    ra, rb = cv(Xa), cv(Xb)
    d = [b - a for a, b in zip(ra, rb)]
    rng = random.Random(SEED)
    boot = sorted(st.mean([rng.choice(d) for _ in d]) for _ in range(2000))
    lo, hi = boot[int(0.025 * len(boot))], boot[int(0.975 * len(boot))]
    print("\n模型 A（9 轴）AUC = %.3f ± %.3f" % (st.mean(ra), st.pstdev(ra)))
    print("模型 B（9 轴+5 句内）AUC = %.3f ± %.3f" % (st.mean(rb), st.pstdev(rb)))
    print("ΔAUC = %+.4f  95%%CI [%+.4f, %+.4f]  （MDE 0.042）" % (st.mean(d), lo, hi))
    print("J1（CI 下界 > 0）：%s" % ("成立" if lo > 0 else "**未能证明**"))
    print("J2（ΔAUC ≥ 0.03）：%s" % ("成立" if st.mean(d) >= 0.03 else "**未成立**"))

    w = fit(Xb, y)
    print("\n模型 B 标准化系数（句内）：")
    for k, v in zip(A9 + IN, w[1:]):
        mark = "  ←" if k in IN else ""
        if k in IN:
            print("  %-8s %+.3f%s" % (k, v, mark))
    # 控制组：去掉标点类特征，看增量还剩多少（防"排版可分"冒充"句法可分"）
    for name, keep in (("C 去掉 cexh", [k for k in IN if k != "cexh"]),
                       ("D 只留 csent", ["csent"])):
        Xc = np.array([[r[k] for k in A9 + keep] for r in rows], float)
        mu3, sd3 = Xc.mean(0), Xc.std(0) + 1e-9
        Xc = (Xc - mu3) / sd3
        rc = cv(Xc)
        dd = [b - a for a, b in zip(ra, rc)]
        b2 = sorted(st.mean([rng.choice(dd) for _ in dd]) for _ in range(2000))
        print("  %-14s AUC = %.3f  ΔAUC vs A = %+.4f  CI [%+.4f, %+.4f]"
              % (name, st.mean(rc), st.mean(dd),
                 b2[int(0.025 * len(b2))], b2[int(0.975 * len(b2))]))
    big = [k for k, v in zip(A9 + IN, w[1:]) if k in IN and abs(v) > 0.3]
    print("\n单特征 AUC（不拟合，直接拿来排序）：")
    for k in IN:
        col = np.array([r[k] for r in rows], float)
        print("  %-8s AUC = %.3f" % (k, auc(col, y)))
    art = {}
    for lab, docs in (("human", Hd), ("machine", Gd)):
        art[lab] = {"hash": round(st.mean([d.count("#") for d in docs]), 2),
                    "nl": round(st.mean([d.count(chr(10)) for d in docs]), 1),
                    "star": round(st.mean([d.count("*") for d in docs]), 2),
                    "cjk": round(st.mean([len(K.hz(d)) for d in docs]), 1)}
    print("\n排版诊断（每篇均值）：%s" % art)
    print("J3（≥1 个句内特征 |系数| > 0.3）：%s" % ("成立：" + ",".join(big) if big else "**未成立**"))

    (ROOT / "results" / "qa_intra_incr.json").write_text(json.dumps(
        {"auc_a": st.mean(ra), "auc_b": st.mean(rb), "d": st.mean(d), "ci": [lo, hi],
         "n_human": len(Hd), "n_machine": len(Gd)}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("\n→ results/qa_intra_incr.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
