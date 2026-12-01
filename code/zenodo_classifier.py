# -*- coding: utf-8 -*-
"""用 Zenodo 24432833 的 11 个透明特征，量「我的样本还有多像机器」。

做法（零生成）：
1. 特征 = 对方 `ipm_common.feature_vector` 的逐字实现（11 维），窗口统一 1000 字。
2. 训练集 = 我的人类（刘慈欣留出 773 窗 + 何夕 311 窗）vs 我的 288 份历史样本，
   5 折分层 CV，逻辑回归（标准化 + L2）。报 CV AUC——这是「这把外部尺子量我这批数据」的上限。
3. 把每个臂（A/B/D/E/F/G/H）与人类留出样本喂进 5 个折模型取平均，报 **P(被判为机器)** 中位。
   人类自身的 P 中位应当接近 0.5 以下（与历史样本同分布不同源）。

用途：给「指标进带」一个多变量的、非我自造的读数——对方特征集是公开实现，不是我为了好看挑的。

用法：python code/zenodo_classifier.py
产出：results/zenodo_clf.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
Z = ROOT / "refs" / "zenodo-24432833" / "core"
sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(Z / "code" / "analysis"))

from ipm_common import FEATURES, feature_vector        # noqa: E402
from calibrate_stratum import load_hexie                # noqa: E402
from split_liucixin import SRC, split_works             # noqa: E402
from run_batch import author_windows                    # noqa: E402

RES = ROOT / "results"
SEED = 20261207

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def fixed(s: str, n: int = 1000) -> str:
    return re.sub(r"\s+", "", str(s))[:n]


def X(ts: list[str]) -> np.ndarray:
    return np.array([feature_vector(fixed(t)) for t in ts], dtype=float)


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    hum = author_windows(pools.get("hold_out_nums", []), by)          # 只留出，不拿何夕做评估
    hum_all = hum + load_hexie()

    reg: list[str] = []
    for d in sorted(RES.glob("samples_reg*")):
        for q in sorted(d.glob("*.md")):
            if not q.name.startswith("_"):
                reg.append(q.read_text(encoding="utf-8", errors="replace"))

    Xh, Xm = X(hum_all), X(reg)
    Xtr = np.vstack([Xh, Xm])
    ytr = np.r_[np.zeros(len(Xh)), np.ones(len(Xm))]

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    aucs, models = [], []
    for tr, te in skf.split(Xtr, ytr):
        m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0))
        m.fit(Xtr[tr], ytr[tr])
        models.append(m)
        aucs.append(float(m.score(Xtr[te], ytr[te])))
    # 用整模再算一次交叉验证 AUC（sklearn 更准）
    from sklearn.model_selection import cross_val_predict
    from sklearn.metrics import roc_auc_score
    full = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=1.0))
    p_cv = cross_val_predict(full, Xtr, ytr, cv=skf, method="predict_proba")[:, 1]
    cv_auc = float(roc_auc_score(ytr, p_cv))
    print("=" * 84)
    print(f"外部特征集（Zenodo 11 维）在我这批数据上的上限：5 折 CV AUC = {cv_auc:.3f}")
    print("=" * 84)

    def p_ai(ts: list[str]) -> float:
        Xa = X(ts)
        return float(np.median(np.mean([m.predict_proba(Xa)[:, 1] for m in models], axis=0)))

    print(f"{'组':<14}{'n':>5}{'P(机器) 中位':>12}   （人类自身应显著 <0.5；历史样本 = 1 的构造上限）")
    out = {"cv_auc": round(cv_auc, 4), "features": FEATURES}
    rows = [("人类-留出", hum), ("人类-何夕", load_hexie()), ("我的288", reg)]
    for batch, arms in (("r6", "abd"), ("r7", "e"), ("r8", "f"), ("r9", "g"), ("r10", "h")):
        for arm in arms:
            ts = [q.read_text(encoding="utf-8", errors="replace")
                  for q in sorted((RES / f"samples_{batch}").glob(f"s*{arm}.md"))]
            if ts:
                rows.append((f"{batch}-{arm.upper()}", ts))
    for name, ts in rows:
        v = p_ai(ts)
        out[name] = {"n": len(ts), "p_ai": round(v, 4)}
        print(f"{name:<14}{len(ts):>5}{v:>12.3f}")

    (RES / "zenodo_clf.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    print(f"\n写入 {RES / 'zenodo_clf.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
