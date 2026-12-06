"""P147 阶段 1：七轴空间内「机器 vs 人类」的线性可分性 AUC，比较 lean6 vs +nosim。

预注册 `plans/444`。纯本地、0 次 LLM 调用。
6 对配对（同 seed/骨架/场景/模型），每池 n=40；人类参考池固定（四位作者窗级特征）。
半拆 LDA：拟合方向用一半，检验用另一半；重复 200 次取均值。ΔAUC = nosim − lean6。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import band_twoside as HB  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = [("A", "p140_L6c", "p128_C", 93001),
         ("B", "p140_L6a", "p138_Cn", 96001),
         ("C", "p140_L6b", "p139_Cn", 99201),
         ("D", "p141_L6d", "p141_Nd", 101201),
         ("E", "p142_L6e", "p142_Ne", 110501),
         ("F", "p142_L6f", "p142_Nf", 112701)]
AX7 = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
OUT = ROOT / "results" / "qq_p147_disp_auc.json"
N = 40
REPS = 200
SEED = 7


def read(p: Path) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            return p.read_text(encoding=enc)
        except Exception:  # noqa: BLE001
            continue
    return ""


def rankauc(neg, pos) -> float:
    """AUC：pos 被排在 neg 之前的概率（Mann-Whitney）。"""
    a = np.concatenate([pos, neg])
    r = np.argsort(np.argsort(a)) + 1.0
    rp = r[: len(pos)]
    return float((rp.sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def lda_auc(Xh, Xm, rng) -> float:
    """半拆：一半拟合 LDA 方向，另一半算 AUC。"""
    ih = rng.permutation(len(Xh))
    im = rng.permutation(len(Xm))
    h1, h2 = ih[: len(ih) // 2], ih[len(ih) // 2:]
    m1, m2 = im[: len(im) // 2], im[len(im) // 2:]
    A, Bm = Xh[h1], Xm[m1]
    S = (np.cov(A.T) + np.cov(Bm.T)) / 2 + np.eye(A.shape[1]) * 1e-6
    mu = np.vstack([A, Bm]).mean(0)
    w = np.linalg.solve(S, A.mean(0) - Bm.mean(0))
    # AUC = P(人类分数 > 机器分数)，即「机器越容易被认出」AUC 越高
    return rankauc((Xm[m2] - mu) @ w, (Xh[h2] - mu) @ w)


def main() -> int:
    hum = json.loads((ROOT / "results" / "qq_human_win_feats.json").read_text(encoding="utf-8"))
    liu = json.loads((ROOT / "results" / "qq_liu_win_feats.json").read_text(encoding="utf-8"))
    H = [np.array(v, float) for v in hum.values()]
    H.append(np.array([liu[str(i)] for i in range(120)], float))
    Xh = np.vstack(H)[:, :]  # 七轴顺序与 AX7 一致
    if Xh.shape[1] != 7:
        print("人类特征列数异常", Xh.shape)
        return 1

    def load(tag):
        fs = sorted((POOL / tag).glob("s1c*.md"))[:N]
        return np.array([[HB.feat(read(p))[k] for k in AX7] for p in fs], float)

    rng = np.random.default_rng(SEED)
    res = {"n": N, "reps": REPS, "pairs": {}}
    print("人类参考 %d 窗；每池 %d 篇" % (len(Xh), N))
    print("\n配对 seed    AUC(lean6)  AUC(+nosim)   ΔAUC")
    d = []
    for name, lt, nt, seed in PAIRS:
        Xl, Xn = load(lt), load(nt)
        if len(Xl) < N or len(Xn) < N:
            print("❌ %s/%s 不足 %d" % (lt, nt, N))
            return 1
        al = float(np.mean([lda_auc(Xh, Xl, rng) for _ in range(REPS)]))
        an = float(np.mean([lda_auc(Xh, Xn, rng) for _ in range(REPS)]))
        dd = an - al
        d.append(dd)
        res["pairs"][name] = {"auc_lean6": round(al, 3), "auc_nosim": round(an, 3),
                              "d_auc": round(dd, 3)}
        print("  %s  %d   %.3f       %.3f      %+.3f" % (name, seed, al, an, dd))

    d = np.array(d)
    mean = float(d.mean())
    same = int((d > 0).sum())
    res.update({"mean_d_auc": round(mean, 3), "n_positive": same,
                "range": [round(float(d.min()), 3), round(float(d.max()), 3)]})
    print("\n合并 ΔAUC = %+.3f（%d/6 同号，范围 [%+.3f, %+.3f]）"
          % (mean, same, d.min(), d.max()))

    d1 = abs(mean) >= 0.03
    d2 = same >= 5 or (6 - same) >= 5
    if d1 and d2:
        v = "D1∧D2 ✅ ⇒ H1：宽度是可判别性的通道（ΔAUC %+.3f）" % mean
    elif d1:
        v = "D1 ✅ 但 D2 ❌（%d/6 同号）⇒ 效应存在但不一致，H1 待定" % same
    else:
        v = "D1 ❌（|ΔAUC| %.3f < 0.03）⇒ 本设计精度下未检出，不能断言解耦，需阶段 2" % abs(mean)
    print("\n==> " + v)
    res["verdict"] = v
    res["D1"] = bool(d1)
    res["D2"] = bool(d2)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
