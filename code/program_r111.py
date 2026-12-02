# -*- coding: utf-8 -*-
"""R111（零 API）：作者归属分类器 —— 独立于判者的连续仪器。

训练：字符 2–4 gram TF-IDF + 逻辑回归，三分类 {刘慈欣, 王晋康, 江南}，5 折交叉验证。
打分：把每个生成臂的样本喂进去，输出 P(刘慈欣) 均值与 95% CI。
用途：与判者排序对照——若分类器与判者不一致，说明判者读的不是"作者风格"这一层。
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np  # noqa: E402
from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.model_selection import cross_val_score, StratifiedKFold  # noqa: E402
from program_r83 import LIU, windows_from  # noqa: E402
from program_r84 import wang_windows  # noqa: E402

J = ROOT / "作品" / "龙族[1-3部全].txt"
S60 = ROOT / "results" / "samples_r60"
S66 = ROOT / "results" / "samples_r66"
S28 = ROOT / "results" / "samples_r28"
S109 = ROOT / "results" / "samples_r109"


def corpus_windows(text: str, n: int, seed: int) -> list[str]:
    rng = random.Random(seed)
    t = text
    out = []
    while len(out) < n and len(t) > 2000:
        st = rng.randrange(0, len(t) - 1200)
        out.append(t[st:st + 480])
    return out


def arm_texts(pattern: str, folder: Path, per_file: int = 3, seed: int = 1) -> list[str]:
    files = sorted(folder.glob(pattern))
    rng = random.Random(seed)
    out = []
    for f in files:
        t = f.read_text(encoding="utf-8")
        for _ in range(per_file):
            if len(t) < 500:
                out.append(t)
                continue
            st = rng.randrange(0, len(t) - 480)
            out.append(t[st:st + 480])
    return out


def main():
    liu = LIU.read_text(encoding="utf-8", errors="ignore")
    X_liu = windows_from(liu, 160)[:160]
    X_wang = wang_windows(160) if len(wang_windows(160)) >= 160 else wang_windows(60)
    X_jiang = corpus_windows(J.read_text(encoding="utf-8", errors="ignore"), 120, 3) if J.exists() else []
    print(f"  训练集：刘 {len(X_liu)}、王 {len(X_wang)}、江 {len(X_jiang)}")
    X = X_liu + X_wang + X_jiang
    y = ["刘"] * len(X_liu) + ["王"] * len(X_wang) + ["江"] * len(X_jiang)

    vec = TfidfVectorizer(analyzer="char", ngram_range=(2, 4), min_df=3, max_features=200000)
    Xv = vec.fit_transform(X)
    clf = LogisticRegression(max_iter=2000, C=1.0)
    cv = cross_val_score(clf, Xv, y, cv=StratifiedKFold(5, shuffle=True, random_state=0))
    print(f"  5 折交叉验证准确率 {cv.mean():.3f} ± {cv.std():.3f}")
    clf.fit(Xv, y)
    liu_idx = list(clf.classes_).index("刘")

    arms = {
        "real_刘(留出)": windows_from(liu, 400)[200:260],
        "real_王(留出)": wang_windows(60)[40:],
        "t": arm_texts("s?t.md", S28),
        "c": arm_texts("s?c.md", S28),
        "d": arm_texts("s?d.md", S28),
        "r44": arm_texts("s?r44.md", ROOT / "results" / "samples_r44"),
        "uneven": arm_texts("s*uneven.md", S60),
        "spec": arm_texts("s*spec.md", S60),
        "d_uneven": arm_texts("s*du.md", S66),
        "base(内容固定)": arm_texts("base_*.md", S109),
        "une(内容固定)": arm_texts("une_*.md", S109),
        "quota(内容固定)": arm_texts("quota_*.md", S109),
    }
    print(f"\n{'臂':<16}{'n':>4}{'P(刘)':>8}{'95%CI':>16}")
    for name, texts in arms.items():
        texts = [t for t in texts if len(t) >= 100]
        if not texts:
            print(f"{name:<16}{0:>4}  （无样本）")
            continue
        P = clf.predict_proba(vec.transform(texts))[:, liu_idx]
        m = P.mean()
        se = P.std(ddof=1) / np.sqrt(len(P)) if len(P) > 1 else 0
        print(f"{name:<16}{len(P):>4}{m:>8.3f}   [{m-1.96*se:.3f}, {m+1.96*se:.3f}]")


if __name__ == "__main__":
    main()
