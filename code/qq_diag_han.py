"""诊断：为什么韩松 p 在 P100（0.724）与本轮（0.626）不一致。逐项复算。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as B  # noqa: E402
from qq_human_band import windows  # noqa: E402

WIN = ROOT / "results" / "qq_human_win_feats.json"
AX = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
EQ = 120


def dmat(X, Y):
    return np.sqrt(((X[:, None, :] - Y[None, :, :]) ** 2).sum(-1))


def liu_feats():
    raw = (ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt").read_bytes()
    for enc in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    return np.array([[B.feat(s)[k] for k in AX] for s in windows(txt)[:EQ]], float)


def p_of(nn_sorted, dv):
    return np.searchsorted(nn_sorted, dv, side="right") / len(nn_sorted)


def build(eq_windows: bool, with_liu: bool):
    d = json.loads(WIN.read_text(encoding="utf-8"))
    base = {a: np.array(v, float) for a, v in d.items()}
    rng = np.random.default_rng(2024)
    Hs = {}
    for a, v in base.items():
        n = min(EQ, len(v)) if eq_windows else len(v)
        sel = rng.choice(len(v), n, replace=False)
        Hs[a] = v[np.sort(sel)]
    if with_liu:
        Hs["刘慈欣"] = liu_feats()
    names = list(Hs)
    H = np.vstack([Hs[a] for a in names])
    idx = np.concatenate([np.full(len(Hs[a]), i) for i, a in enumerate(names)])
    mu, sd = H.mean(0), H.std(0, ddof=1)
    Z = (H - mu) / sd
    D = dmat(Z, Z)
    np.fill_diagonal(D, np.inf)
    Dx = np.where(idx[:, None] == idx[None, :], np.inf, D)
    nn = np.sort(Dx.min(1))
    res = {}
    for i, a in enumerate(names):
        dv = Dx.min(1)[idx == i]
        res[a] = (float(np.median(p_of(nn, dv))), len(dv))
    return res, len(nn)


print("情景 1：等 120 窗口 × 4 人（P100 配置 A）")
r, n = build(True, True)
print("  n=%d  %s" % (n, {k: (round(v[0], 3), v[1]) for k, v in r.items()}))

print("\n情景 2：等 120 窗口 × 3 人（无刘慈欣）")
r, n = build(True, False)
print("  n=%d  %s" % (n, {k: (round(v[0], 3), v[1]) for k, v in r.items()}))

print("\n情景 3：全池 × 3 人")
r, n = build(False, False)
print("  n=%d  %s" % (n, {k: (round(v[0], 3), v[1]) for k, v in r.items()}))

print("\n情景 4：全池 × 4 人")
r, n = build(False, True)
print("  n=%d  %s" % (n, {k: (round(v[0], 3), v[1]) for k, v in r.items()}))
