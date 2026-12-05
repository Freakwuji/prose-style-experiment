"""P18：句子表面属性能否预测 |d|（`plans/270`）。纯本地，0 次生成调用。

113 批 × 15 个原始文本统计 → 岭回归 + 留一批 CV，报 LOO R² 与单变量 ρ。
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

import band_twoside as B  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
BAND = ROOT / "results" / "qq_lever_band.json"
OUT = ROOT / "results" / "qq_sentence_d.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
PER = 80

SENT = re.compile(r"[^。！？!?…]+[。！？!?…]+")
QUOTE = re.compile(r"[“\"][^”\"]{1,400}[”\"]")
FEATS = ["句长均值", "句长CV", "最长句", "短句比", "长句比", "对话占比", "逗号率", "句号率",
         "的率", "了率", "二元TTR", "段均长", "4gram覆盖", "指示代词率", "连词率"]


def stats(text: str) -> list[float]:
    body = text.strip()
    n = max(len(body), 1)
    sents = [s for s in SENT.findall(body) if len(s.strip()) > 1]
    L = np.array([len(s) for s in sents], float) if sents else np.array([0.0])
    q = sum(len(m) for m in QUOTE.findall(body))
    c = Counter(body)
    paras = [p for p in body.split("\n") if p.strip()]
    big = Counter(body[i:i + 2] for i in range(len(body) - 1))
    g4 = Counter(body[i:i + 4] for i in range(len(body) - 3))
    return [
        float(L.mean()), float(L.std() / (L.mean() + 1e-9)), float(L.max()),
        float((L <= 10).mean()), float((L >= 60).mean()), q / n,
        c["，"] / n * 100, c["。"] / n * 100, c["的"] / n * 100, c["了"] / n * 100,
        len(big) / max(sum(big.values()), 1),
        float(np.mean([len(p) for p in paras])) if paras else 0.0,
        sum(v for v in g4.values() if v > 1) / max(sum(g4.values()), 1),
        (c["这"] + c["那"] + c["其"]) / n * 100,
        sum(c[k] for k in "而并且因所") / n * 100,
    ]


def spearman(x, y) -> float:
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    rx -= rx.mean()
    ry -= ry.mean()
    return float(rx @ ry / (np.linalg.norm(rx) * np.linalg.norm(ry) + 1e-12))


def ridge_loo(X: np.ndarray, y: np.ndarray, lam: float = 1.0) -> tuple[float, np.ndarray]:
    mu, sd = X.mean(0), X.std(0, ddof=1)
    sd[sd == 0] = 1.0
    Z = (X - mu) / sd
    ym = y.mean()
    n = len(y)
    pred = np.zeros(n)
    for i in range(n):
        m = np.ones(n, bool)
        m[i] = False
        A = Z[m]
        w = np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ (y[m] - ym))
        pred[i] = ym + Z[i] @ w
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    w_full = np.linalg.solve(Z.T @ Z + lam * np.eye(Z.shape[1]), Z.T @ (y - ym))
    return 1 - ss_res / ss_tot, w_full


def main() -> int:
    band = json.loads(BAND.read_text(encoding="utf-8"))
    d = json.loads((ROOT / "results" / "qq_human_vs_gen2.json").read_text(encoding="utf-8"))
    H = np.array([r["x"] for r in d["human"]], float)
    mu, sd = H.mean(0), H.std(0, ddof=1)

    rows = []
    for r in band["rows"]:
        tag, scene = r["tag"], r["scene"]
        fs = sorted(POOL.joinpath(tag).glob("s%dc*.md" % scene))
        if len(fs) == 0:
            fs = sorted(POOL.joinpath(tag).glob("*.md"))
        fs = fs[:PER]
        if len(fs) < 40:
            continue
        # |d| 直接复用普查结果（同口径：七轴、前 80 份），避免重复 9000 次 feat
        l2 = float(r["l2"])
        agg = np.array([stats(p.read_text(encoding="utf-8-sig")) for p in fs], float).mean(0)
        rows.append({"tag": tag, "scene": scene, "n": len(fs), "l2": l2, "x": agg.tolist()})
    print("可用批次 %d" % len(rows))

    X = np.array([r["x"] for r in rows], float)
    y = np.array([r["l2"] for r in rows], float)

    print("\n=== 单变量 Spearman ρ（与 |d|）===")
    rhos = [(f, spearman(X[:, i], y)) for i, f in enumerate(FEATS)]
    for f, r in sorted(rhos, key=lambda t: -abs(t[1])):
        print("  %-10s ρ=%+.3f" % (f, r))

    r2, w = ridge_loo(X, y, lam=1.0)
    print("\n=== 岭回归（15 特征，LOO）=== LOO R² = %+.3f" % r2)
    for f, wi in sorted(zip(FEATS, w), key=lambda t: -abs(t[1]))[:6]:
        print("  %-10s 标准化系数 %+.3f" % (f, wi))

    sub = [r for r in rows if r["scene"] == 1]
    if len(sub) >= 15:
        Xs = np.array([r["x"] for r in sub], float)
        ys = np.array([r["l2"] for r in sub], float)
        r2s, _ = ridge_loo(Xs, ys, lam=1.0)
        print("\n仅场景 1（n=%d）：LOO R² = %+.3f" % (len(sub), r2s))
    else:
        r2s = float("nan")

    c1 = r2 >= 0.50
    c2 = r2 < 0.20
    c3 = 0.20 <= r2 < 0.50
    print("\n判据(plans/270 §三)：C1 R²>=0.50=%s | C2 R²<0.20=%s | C3 部分=%s" % (c1, c2, c3))
    if c1:
        print("  ⇒ 句子表面属性可解释大部分 |d|，按系数方向调文本。")
    elif c2:
        print("  ⇒ 解释不了，|d| 由配方/材料等结构因素决定。")
    else:
        print("  ⇒ 部分可预测，只报方向不承诺幅度。")

    OUT.write_text(json.dumps({"n": len(rows), "feats": FEATS,
                               "rhos": {f: round(r, 3) for f, r in rhos},
                               "loo_r2": round(r2, 3), "loo_r2_scene1": round(r2s, 3) if r2s == r2s else None,
                               "coef": {f: round(float(v), 3) for f, v in zip(FEATS, w)},
                               "rows": rows,
                               "criteria": {"C1": bool(c1), "C2": bool(c2), "C3": bool(c3)}},
                              ensure_ascii=False), encoding="utf-8")
    print("\n已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
