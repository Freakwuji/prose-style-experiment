"""P127：键级归因（预注册并入本轮 plans/426）——哪些 fill 键压纹理、哪些放编排。

对 162 个池（S13）与其纹理 S7（83 池有缓存）做指示变量最小二乘：
S ~ Σ [键在池名中出现] + 族指示（r64a/r8k/lean6/a_/p76/p8x…）+ 常数。
**观察性分析，只作下一批生成的选键依据，不作因果断言。** 零 LLM。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
ARR = ROOT / "results" / "qq_arrange_sweep.json"
TEN = ROOT / "results" / "qq_axis_tension.json"
OUT = ROOT / "results" / "qq_key_attrib.json"
KEYS = ["seam2", "seam1", "seam", "nobare", "nb2", "c2fill", "nosim", "sim12", "zeroana",
        "charhook", "charhookz", "holdobj", "lema3", "long2", "short", "short2", "dense",
        "dense4", "oneclause", "subj", "subj10", "pron", "pov", "tight", "nohead", "quota45",
        "zeroall", "nofig", "figquota", "figquota2", "inword", "openword", "openfew", "base"]
FAMILIES = {"r64a": "r64a", "r8k": "r8k", "lean6": "lean6", "a_": "a_", "p76": "p76",
            "p8": "p80s", "qm_": "qm", "seam2_1": "seam2_1", "c_": "c_"}


def main() -> int:
    arr = json.loads(ARR.read_text(encoding="utf-8"))
    ten = {r["tag"]: r["S7"] for r in json.loads(TEN.read_text(encoding="utf-8"))["rows"]}
    rows = [(k, v["S"], ten.get(k)) for k, v in arr.items()
            if not k.startswith("_") and isinstance(v, dict) and "S" in v]
    print("池 %d（其中有纹理 S7 的 %d）" % (len(rows), sum(1 for r in rows if r[2] is not None)))

    feats, names = [], []
    for tag, s13, s7 in rows:
        f = [1.0]
        for k in KEYS:
            f.append(1.0 if k in tag else 0.0)
        for pre in FAMILIES:
            f.append(1.0 if tag.startswith(pre) else 0.0)
        feats.append(f)
    names = ["const"] + KEYS + list(FAMILIES)
    F = np.array(feats)
    # 去掉全 0 / 常数列
    keep = [i for i in range(F.shape[1]) if F[:, i].std() > 0]
    F = F[:, keep]; names = [names[i] for i in keep]

    for label, col, idx in (("编排 S13", 1, None), ("纹理 S7", 2, None)):
        y = np.array([r[col] if r[col] is not None else np.nan for r in rows], float)
        m = ~np.isnan(y)
        X = F[m]
        if X.shape[0] < len(names) + 2:
            print("  %s：样本不足（%d 池 / %d 变量）" % (label, X.shape[0], len(names)))
            continue
        beta, *_ = np.linalg.lstsq(X, y[m], rcond=None)
        pred = X @ beta
        r2 = 1 - float(((y[m] - pred) ** 2).sum() / ((y[m] - y[m].mean()) ** 2).sum())
        print("\n=== %s（n=%d，R²=%.2f）===" % (label, m.sum(), r2))
        order = np.argsort(beta)
        print("  最负（压低该指标）5 个：%s" % [(names[i], round(beta[i], 2)) for i in order[:5] if i])
        print("  最正（抬高该指标）5 个：%s" % [(names[i], round(beta[i], 2)) for i in order[::-1][:5] if i])
        if col == 1:
            b13 = dict(zip(names, beta))
        else:
            b7 = dict(zip(names, beta))

    # 目标方向：S13 ↑ / S7 ↓
    if "b13" in dir() or True:
        try:
            both = [(k, round(b13.get(k, 0.0), 2), round(b7.get(k, 0.0), 2))
                    for k in KEYS if b13.get(k, 0) > 0.10 and b7.get(k, 0) < -0.10]
            print("\n=== 同时满足「放编排 + 压纹理」的键 ===")
            for k, a, b in sorted(both, key=lambda x: x[1] - x[2], reverse=True):
                print("  %-10s ΔS13 %+.2f  ΔS7 %+.2f" % (k, a, b))
            if not both:
                print("  无")
            OUT.write_text(json.dumps({"keys": KEYS, "beta13": {k: round(v, 3) for k, v in b13.items()},
                                       "beta7": {k: round(v, 3) for k, v in b7.items()},
                                       "both": both}, ensure_ascii=False, indent=1), encoding="utf-8")
            print("\n已写 %s" % OUT.name)
        except NameError:
            print("拟合不全，未输出候选键")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
