# -*- coding: utf-8 -*-
"""成品率对「锚的选择」有多敏感？（`plans/370` 预注册的执行脚本，零调用）

锚：A=band_twoside.H（开篇混合中位）；B=三作者中段窗口按 n 加权混合；C_a=中段单作者。
判据：任一替换锚与 A 的 Spearman ρ<0.80 ⇒ 排名对锚敏感。

用法：python -X utf8 code/qa_anchor_sensitivity.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS  # noqa: E402

AXES = ["O3c", "O3", "S1", "C2", "C", "Bc", "ci"]
FIELDS = ["len", "Bc", "C", "C2", "C3", "O3", "O3c", "S1", "ci"]
IDX = {f: i for i, f in enumerate(FIELDS)}
MIN_N = 60


def spearman(a: dict, b: dict) -> float:
    keys = [k for k in a if k in b]
    n = len(keys)
    if n < 3:
        return float("nan")

    def ranks(d):
        s = sorted(keys, key=lambda k: -d[k])
        r = {}
        i = 0
        while i < len(s):
            j = i
            while j + 1 < len(s) and d[s[j + 1]] == d[s[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for t in range(i, j + 1):
                r[s[t]] = avg
            i = j + 1
        return r

    ra, rb = ranks(a), ranks(b)
    ma = sum(ra.values()) / n
    mb = sum(rb.values()) / n
    num = sum((ra[k] - ma) * (rb[k] - mb) for k in keys)
    da = sum((ra[k] - ma) ** 2 for k in keys) ** 0.5
    db = sum((rb[k] - mb) ** 2 for k in keys) ** 0.5
    return num / (da * db) if da and db else 0.0


def strict_v1(rows, A):
    """本线交付的「三档严格」：len门 ∧ C3==0 ∧ 仅 O3c 在带内（见 qa_verify_from_export._strict L36）。"""
    k = 0
    for r in rows:
        if r[IDX["C3"]] != 0:
            continue
        if not (600 <= r[IDX["len"]] <= 900):
            continue
        if 0.7 * A["O3c"] <= r[IDX["O3c"]] <= 1.4 * A["O3c"]:
            k += 1
    return k / len(rows) if rows else 0.0


def strict_v2(rows, A):
    """band_twoside.two_side 形状：七轴全部在带内。"""
    k = 0
    for r in rows:
        if r[IDX["C3"]] != 0:
            continue
        if not (600 <= r[IDX["len"]] <= 900):
            continue
        ok = True
        for ax in AXES:
            v = r[IDX[ax]]
            if not (0.7 * A[ax] <= v <= 1.4 * A[ax]):
                ok = False
                break
        if ok:
            k += 1
    return k / len(rows) if rows else 0.0


def main() -> int:
    exp = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    pa = json.loads((ROOT / "results" / "qa_author_anchor.json").read_text(encoding="utf-8"))
    can = exp["canon"]

    A = dict(BS.H)
    per = pa["per_author"]
    tot = sum(s["n_windows"] for s in per.values())
    B = {ax: sum(per[nm][ax]["mean"] * per[nm]["n_windows"] for nm in per) / tot for ax in AXES}
    anchors = {"A_开篇混合": A, "B_中段混合": B}
    for nm in per:
        anchors["C_" + nm] = {ax: per[nm][ax]["mean"] for ax in AXES}

    print("=== 三种锚的七轴 ===")
    print("%-12s %s" % ("锚", " ".join("%7s" % a for a in AXES)))
    for nm, v in anchors.items():
        print("%-12s %s" % (nm, " ".join("%7.2f" % v[a] for a in AXES)))

    arms = exp["arms"]
    use = {k: v["rows"] for k, v in arms.items() if len(v["rows"]) >= MIN_N}
    print("\n参与排名的臂：%d 条（n>=%d）" % (len(use), MIN_N))

    out = dict(anchors=anchors, n_arms=len(use), variants={})
    for vname, fn in (("V1_仅O3c带_交付口径", strict_v1), ("V2_七轴带", strict_v2)):
        print("\n########## %s ##########" % vname)
        rates = {nm: {k: fn(rows, an) for k, rows in use.items()} for nm, an in anchors.items()}
        print("=== 各锚下严格率（前 5）===")
        for nm in anchors:
            top = sorted(rates[nm].items(), key=lambda x: -x[1])[:5]
            print("%-12s %s" % (nm, "  ".join("%s=%.1f%%" % (t, 100 * r) for t, r in top)))
        print("=== 与 A 的 Spearman ρ ===")
        verdict = False
        for nm in anchors:
            if nm == "A_开篇混合":
                continue
            rho = spearman(rates["A_开篇混合"], rates[nm])
            tA = max(rates["A_开篇混合"], key=rates["A_开篇混合"].get)
            tX = max(rates[nm], key=rates[nm].get)
            if rho < 0.80:
                verdict = True
            print("  %-12s rho=%6.3f  top1: %s -> %s  %s"
                  % (nm, rho, tA, tX, "FLAG rho<0.80" if rho < 0.80 else "ok"))
        meanA = sum(rates["A_开篇混合"].values()) / len(use)
        print("B-A 严格率整体位移：%+.2f pp" % (100 * (sum(rates["B_中段混合"].values()) / len(use) - meanA)))
        for nm in per:
            print("  C_%s - A：%+.2f pp" % (nm, 100 * (sum(rates["C_" + nm].values()) / len(use) - meanA)))
        print("判决：**%s**" % ("排名对锚敏感（存在 rho<0.80）" if verdict else "排名对锚稳健"))
        out["variants"][vname] = dict(rates=rates,
                                      verdict="sensitive" if verdict else "robust",
                                      b_minus_a_pp=100 * (sum(rates["B_中段混合"].values()) / len(use) - meanA))
    (ROOT / "results" / "qa_anchor_sensitivity.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 results/qa_anchor_sensitivity.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
