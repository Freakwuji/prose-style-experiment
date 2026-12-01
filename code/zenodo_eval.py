# -*- coding: utf-8 -*-
"""与 Zenodo 10.5281/zenodo.24432833（Stylometric Smoothing, IPM 在审）对表。

三件事，全部零生成：
1. **他们的数**：从 `per_text_features_all_windows.csv` 取 8 组 × 11 特征（primary 窗），
   算 Human − AI 的差与 Cohen's d。
2. **长度敏感性**：用他们的 1050 篇生成原文，按他们的 `fixed()` 截 2200 与 1000 两档重算 11 特征，
   量化「窗口长度」对每个特征的影响——决定哪些特征可以跨长度比较。
3. **我的数**：用他们**逐字的实现**（`ipm_common.feature_vector`）在我的语料上重算同 11 特征，
   给出 ①我的人类 vs 我的机器 的 AUC（哪个特征在我这里真有判别力）
   ②我的样本落在他们 Human→AI 那条轴上的什么位置。

依赖：`refs/zenodo-24432833/core/code/analysis/ipm_common.py`（MIT）。需要 pandas/numpy。

用法：python code/zenodo_eval.py
产出：results/zenodo_eval.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
Z = ROOT / "refs" / "zenodo-24432833" / "core"
sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(Z / "code" / "analysis"))

from ipm_common import FEATURES, feature_vector            # noqa: E402  他们的实现

from calibrate_stratum import load_hexie                    # noqa: E402
from split_liucixin import SRC, split_works                 # noqa: E402
from run_batch import author_windows                        # noqa: E402

RES = ROOT / "results"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# 窗口长度敏感的特征（名词性）：截断会强烈影响
LEN_SENSITIVE = {"char_ttr", "bigram_div", "rare_share", "trigram_repetition", "punct_entropy"}


def fixed(s: str, n: int) -> str:
    return re.sub(r"\s+", "", str(s))[:n]


def feats(texts: list[str], n: int) -> np.ndarray:
    rows = [feature_vector(fixed(t, n)) for t in texts]
    return np.array(rows, dtype=float)


def auc(pos: np.ndarray, neg: np.ndarray) -> float:
    """Mann-Whitney AUC（pos 应更高时 >0.5）。"""
    allv = np.concatenate([pos, neg])
    order = allv.argsort()
    ranks = np.empty_like(order, dtype=float)
    ranks[order] = np.arange(1, len(allv) + 1)
    rp = ranks[: len(pos)].sum()
    return float((rp - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def main() -> int:
    out: dict = {}

    # ---------- 1. 他们的数 ----------
    d = pd.read_csv(Z / "data" / "features" / "per_text_features_all_windows.csv",
                    encoding="utf-8-sig")
    p = d[d.window == "primary"]
    gmeans = p.groupby("group")[FEATURES].mean()
    h = gmeans.loc["Human"]
    print("=" * 104)
    print("【他们的数】Zenodo 24432833 primary 窗（2200 字）｜150 人类（晋江）vs 各生成的组均值")
    print("=" * 104)
    cols = ["Human", "DS09-D", "DS09-O", "DS-May", "QW09-O"]
    print(f"{'特征':<22}" + "".join(f"{c:>10}" for c in cols))
    for f in FEATURES:
        print(f"{f:<22}" + "".join(f"{gmeans.loc[c, f]:>10.3f}" for c in cols))
    ds = {}
    for f in FEATURES:
        a = p.loc[p.group == "Human", f].to_numpy()
        b = p.loc[p.group == "DS09-D", f].to_numpy()      # 去掉风格要求 → 对应我的 A 臂
        sd = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
        ds[f] = {"human": float(a.mean()), "ds09d": float(b.mean()),
                 "gap_h_minus_ai": float(a.mean() - b.mean()),
                 "cohen_d": float((a.mean() - b.mean()) / sd) if sd else 0.0}
    out["their"] = {"group_means": gmeans.round(4).to_dict(), "vs_DS09_D": ds}

    # ---------- 2. 长度敏感性 ----------
    gt = pd.read_csv(Z / "data" / "generated_texts" / "generated_texts_1050.csv",
                     encoding="utf-8-sig")
    # 生成文件用论文组名（DS-Nov-C = 去掉风格要求 = 代码里的 DS09-D）
    gt = gt[gt.group == "DS-Nov-C"]
    texts = gt.cleaned_text.astype(str).tolist()
    f22, f10 = feats(texts, 2200), feats(texts, 1000)
    if f22.ndim == 1:
        f22, f10 = f22.reshape(len(texts), -1), f10.reshape(len(texts), -1)
    print(f"\n【长度敏感性】用他们的 {len(texts)} 篇 DS09-D 原文，2200 字 vs 1000 字 重算（同文本截断）")
    print(f"{'特征':<22}{'2200':>10}{'1000':>10}{'Δ%':>9}  判定")
    len_eff = {}
    for j, f in enumerate(FEATURES):
        m22, m10 = f22[:, j].mean(), f10[:, j].mean()
        pct = 100 * (m10 - m22) / abs(m22) if m22 else 0.0
        verdict = "长度敏感" if abs(pct) > 15 else "稳"
        len_eff[f] = {"m2200": round(float(m22), 4), "m1000": round(float(m10), 4),
                      "pct": round(float(pct), 1), "stable": bool(abs(pct) <= 15)}
        print(f"{f:<22}{m22:>10.3f}{m10:>10.3f}{pct:>8.0f}%  {verdict}")
    out["length_effect"] = len_eff

    # ---------- 3. 我的语料 ----------
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    hum_liu = author_windows(pools.get("hold_out_nums", []), by)
    hum_hex = load_hexie()
    hum = hum_liu + hum_hex

    mine: dict[str, list[str]] = {}
    reg: list[str] = []
    for dd in sorted(RES.glob("samples_reg*")):
        for q in sorted(dd.glob("*.md")):
            if not q.name.startswith("_"):
                reg.append(q.read_text(encoding="utf-8", errors="replace"))
    mine["我的288"] = reg
    for batch, arms in (("r6", "abd"), ("r7", "e"), ("r8", "f"), ("r9", "g")):
        for arm in arms:
            ts = [q.read_text(encoding="utf-8", errors="replace")
                  for q in sorted((RES / f"samples_{batch}").glob(f"s*{arm}.md"))]
            if ts:
                mine[f"{batch}-{arm.upper()}"] = ts

    H = feats(hum, 1000)
    print(f"\n【我的语料】用他们的实现、统一 1000 字窗｜人类 {len(hum)} 窗（留出 773 + 何夕 311）")
    print(f"{'特征':<22}{'人类':>9}" + "".join(f"{k:>9}" for k in mine) + f"{'AUC(人vs288)':>13}")
    my = {}
    for j, f in enumerate(FEATURES):
        row = {"human": float(H[:, j].mean())}
        for k, ts in mine.items():
            row[k] = float(feats(ts, 1000)[:, j].mean())
        a = auc(H[:, j], feats(reg, 1000)[:, j])
        row["auc_human_vs_288"] = round(max(a, 1 - a), 3)
        my[f] = row
        cells = "".join(f"{row[k]:>9.3f}" for k in mine)
        print(f"{f:<22}{row['human']:>9.3f}{cells}{row['auc_human_vs_288']:>13.3f}")
    out["mine"] = my

    # ---------- 4. 方向一致性 ----------
    print("\n【方向一致性】他们的人类→AI 方向 vs 我的人类→我的288 方向（只用长度稳的特征）")
    print(f"{'特征':<22}{'他们Δ(人−AI)':>14}{'我Δ(人−288)':>14}  判定")
    agree = []
    for f in FEATURES:
        if not len_eff[f]["stable"]:
            continue
        th = ds[f]["gap_h_minus_ai"]
        me = my[f]["human"] - my[f]["我的288"]
        same = bool(np.sign(th) == np.sign(me) and abs(th) > 1e-9 and abs(me) > 1e-9)
        verdict = "同向" if same else ("反向" if abs(th) > 1e-9 and abs(me) > 1e-9 else "零")
        agree.append({"feature": f, "their_gap": round(th, 3), "my_gap": round(me, 3),
                      "verdict": verdict})
        print(f"{f:<22}{th:>14.3f}{me:>14.3f}  {verdict}")
    out["direction"] = agree

    (RES / "zenodo_eval.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    print(f"\n写入 {RES / 'zenodo_eval.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
