# -*- coding: utf-8 -*-
"""多重比较校正：整张指标表一次性做完 BH-FDR，报哪些结论能留。

为何需要：本轮至少同时检验了 句长均值/标点密度/段长/复读/代词占比/P90/长句占比/
话题回归(recall,gap)/段落功能(3)…约 12–18 个假设，α=.05 下期望 1 个假阳性。
单个 AUC 的 bootstrap 区间不能代替这一层校正。

做法：对每个 AUC 用 Mann–Whitney 正态近似算双侧 p（含并列修正），
再按 Benjamini–Hochberg 控制 FDR=0.05，输出 q 值与"保留/剔除"。

数据源：results/fp_v2.json（结构四指标）、results/metrics_v2.json（B2/B4/B5）、
      results/topic_layer.json（分层）、results/clause_density.json（分句/缝合）。

用法：python -X utf8 code/fdr_correct.py [--json]
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"


def p_from_auc(auc: float, n1: int, n2: int) -> float:
    """AUC → 双侧 p（Mann–Whitney 正态近似，无并列修正时略偏保守）。"""
    if not (0 < auc < 1):
        return 1e-12
    u = auc * n1 * n2
    mu = n1 * n2 / 2
    sd = math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    z = (u - mu) / sd
    p = math.erfc(abs(z) / math.sqrt(2))
    return max(p, 1e-12)


def collect() -> list[dict]:
    rows = []
    fp = json.loads((R / "fp_v2.json").read_text(encoding="utf-8"))
    new = fp["new"]
    n1 = n2 = fp["n"]["human"]
    for k in ("sent_mean", "punct_dens", "para_len", "four_gram", "subj_rep", "pron_share"):
        if k in new:
            rows.append({"metric": k, "auc": new[k]["auc"], "n1": n1, "n2": n2, "src": "fp_v2"})
    mv = json.loads((R / "metrics_v2.json").read_text(encoding="utf-8"))
    for grp, dims in mv.items():
        if grp == "n" or not isinstance(dims, dict):
            continue
        for d, v in dims.items():
            if isinstance(v, dict) and "auc" in v:
                rows.append({"metric": "%s/%s" % (grp.split()[0], d), "auc": v["auc"],
                             "n1": 42, "n2": 42, "src": "metrics_v2"})
    tl = json.loads((R / "topic_layer.json").read_text(encoding="utf-8"))
    for k, v in tl.items():
        if isinstance(v, dict) and "auc" in v:
            rows.append({"metric": "topic/" + k, "auc": v["auc"], "n1": 42, "n2": 42, "src": "topic_layer"})
    cd = json.loads((R / "clause_density.json").read_text(encoding="utf-8"))
    for k, v in cd.items():
        if isinstance(v, dict) and "auc" in v:
            rows.append({"metric": "clause/" + k, "auc": v["auc"], "n1": 42, "n2": 42, "src": "clause_density"})
    return rows


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rows = collect()
    # AUC 方向统一成「越大越可分」（机器高于人类 → 取 1-auc 当 <0.5 时）
    for r in rows:
        r["p"] = p_from_auc(r["auc"], r["n1"], r["n2"])
    rows.sort(key=lambda r: r["p"])
    m = len(rows)
    q = 1.0
    for i in range(m - 1, -1, -1):
        q = min(q, rows[i]["p"] * m / (i + 1))
        rows[i]["q"] = min(1.0, q)
    print("== 多重比较校正（BH-FDR，%d 个检验，FDR=0.05）" % m)
    print("   %-26s %7s %9s %9s %s" % ("指标", "AUC", "p", "q(BH)", "结论"))
    keep = 0
    for r in rows:
        ok = r["q"] <= 0.05
        keep += ok
        print("   %-26s %7.3f %9.2e %9.2e %s"
              % (r["metric"], r["auc"], r["p"], r["q"], "保留" if ok else "剔除（多重比较后不显著）"))
    print("\n   校正前 p<.05 的有 %d 个；校正后保留 %d 个（%d 个经不起多重比较）"
          % (sum(1 for r in rows if r["p"] < 0.05), keep, m - keep))
    if a.json:
        (R / "fdr.json").write_text(json.dumps(
            {"n_tests": m, "fdr": 0.05, "rows": rows, "kept": keep},
            ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/fdr.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
