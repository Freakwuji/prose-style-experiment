"""P163 分析：孤立比喻臂（`simlen` vs `simlen_orphan`）。

判据已锁死在 `plans/474`（判官启动前）。本文件只执行，不改判据。

## 判据（记 Δ = acc(orphan) − acc(simlen)）

| 结果 | 判定 |
|---|---|
| Δ ≥ +0.03 且两口径 CI 均不含 0 | **H1 成立：支撑结构是关键** |
| \\|Δ\\| ≤ 0.015 | **H0：数量/有无才是关键** |
| Δ ≥ +0.025 但 CI 含 0 | **方向符合但功效不足**（MDE≈0.037），不称成立 |
| 其余 | 部分/未定 |

## 预先承诺的三项分析（`plans/474 §九`）

1. 主分析：全 120 篇
2. 敏感性 1：剔除 `C|18`、`D|19`（ΔC 超阈的两篇）
3. 敏感性 2：剔除 max(C) > 12 的热文本

若主分析与敏感性在方向或显著性上不一致 ⇒ **以"未成立"报**。

用法：
    python -X utf8 code/qq_a163.py
输出：
    results/qq_p163_summary.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
import qq_paired_boot as PB  # noqa: E402
from qq_recompute_all import twoway  # noqa: E402  唯一权威双向实现（plans/472）

PAIRS = list(PB.PAIRS_DEFAULT)
TREAT, CTRL = "orphan", "simlen"
ABS = ROOT / "results" / "qq_p163_abs.json"
TXT = ROOT / "results" / "qq_p163_orphan_texts.json"
OUT = ROOT / "results" / "qq_p163_summary.json"
MDE = 0.037          # plans/474 §五，按 P162 实测半宽 0.0267 推
EXCL = [("C", 18), ("D", 19)]
P162_SIMLEN_ACC = 0.6483   # 内建一致性锚点（plans/473）


def load_rec():
    d = json.loads(ABS.read_text(encoding="utf-8"))
    return d["records"], d.get("meta", {})


def acc(rec, cond, sub=None):
    v = [r["correct"] for r in rec.values() if r["cond"] == cond and (sub is None or sub(r))]
    return (float(np.mean(v)) if v else float("nan")), len(v)


def run(rec, label, sub=None, quiet=False):
    sub_rec = {k: r for k, r in rec.items() if sub is None or sub(r)}
    a_t, n_t = acc(sub_rec, TREAT)
    a_c, n_c = acc(sub_rec, CTRL)
    r = PB.paired_ci(sub_rec, TREAT, CTRL, pairs=PAIRS, n_boot=8000, seed=0)
    t = twoway(sub_rec, TREAT, CTRL)
    out = {"label": label, "n": n_t + n_c, "acc_orphan": round(a_t, 4), "acc_simlen": round(a_c, 4),
           "delta": r["delta"], "ci_item": r["ci"], "hw_item": r["half_width"],
           "ci_twoway": t["ci"], "hw_twoway": t["half_width"],
           "n_pos": r["n_pos"], "n_neg": r["n_neg"], "per_pair": r["per_pair"]}
    if not quiet:
        print("  %-26s Δ %+.4f (%d/%d) | 篇 %s (%.4f) | 双向 %s (%.4f)"
              % (label, out["delta"], out["n_pos"], out["n_pos"] + out["n_neg"],
                 out["ci_item"], out["hw_item"], out["ci_twoway"], out["hw_twoway"]))
    return out


def main() -> int:
    rec, meta = load_rec()
    if not rec:
        print("!! 没有判定记录")
        return 1
    pairs_present = {r["pair"] for r in rec.values()}
    n = len(rec)
    print("=== P163：simlen vs 孤立比喻（套话化喻体），n=%d ===" % n)
    if len(pairs_present) < len(PAIRS):
        print("!! 未跑完：仅 %d/%d 对（%d/2400）" % (len(pairs_present), len(PAIRS), n))
        return 2

    a_t, _ = acc(rec, TREAT)
    a_c, _ = acc(rec, CTRL)
    print("  simlen  acc %.4f（n=%d）" % (a_c, sum(1 for r in rec.values() if r["cond"] == CTRL)))
    print("  orphan  acc %.4f（n=%d）" % (a_t, sum(1 for r in rec.values() if r["cond"] == TREAT)))

    # 一致性锚点
    print("\n[内建一致性] 本臂 simlen %.4f vs P162 的 simlen %.4f ⇒ 差 %+.4f%s"
          % (a_c, P162_SIMLEN_ACC, a_c - P162_SIMLEN_ACC,
             "  ⚠️ 超 0.03，需查" if abs(a_c - P162_SIMLEN_ACC) > 0.03 else "  ✅ 在噪声内"))

    print("\n[主分析与预先承诺的敏感性分析]")
    main_r = run(rec, "主分析（全 120 篇）")
    s1 = run(rec, "敏感性1 剔除超阈2篇", lambda r: (r["pair"], r["item"]) not in EXCL)

    tx = json.loads(TXT.read_text(encoding="utf-8"))["texts"]
    hot = set()
    for k, t in tx.items():
        c = max(t["ax_src"]["C"], t["ax_new"]["C"])
        if c > 12:
            p, i = k.split("|")
            hot.add((p, int(i)))
    s2 = run(rec, "敏感性2 剔除C>12热文本", lambda r: (r["pair"], r["item"]) not in hot)

    # 顺序分裂（预注册：只在一种顺序成立 ⇒ 判未成立）
    print("\n[顺序分裂（预注册：只在一种顺序成立 ⇒ 判未成立）]")
    mh = run(rec, "  MH（机器在前）", lambda r: r["order"] == "MH")
    hm = run(rec, "  HM（机器在后）", lambda r: r["order"] == "HM")
    same_sign = (mh["delta"] > 0) == (hm["delta"] > 0)
    both_ge003 = min(mh["delta"], hm["delta"]) >= 0.03
    print("    MH %+.4f / HM %+.4f ⇒ 同号=%s，两者都≥+0.03=%s" % (mh["delta"], hm["delta"], same_sign, both_ge003))

    # 逐对表
    print("\n[逐对]")
    for p in PAIRS:
        a, na = acc(rec, TREAT, lambda r, p=p: r["pair"] == p)
        b, nb = acc(rec, CTRL, lambda r, p=p: r["pair"] == p)
        print("  %s  simlen %.3f  orphan %.3f  Δ %+.3f  (n=%d/%d)" % (p, b, a, a - b, nb, na))

    # 剂量（预注册：只报相关，不作主张）
    rows = []
    for k, t in tx.items():
        p, i = k.split("|")
        v = [r["correct"] for r in rec.values() if r["pair"] == p and r["item"] == int(i) and r["cond"] == TREAT]
        w = [r["correct"] for r in rec.values() if r["pair"] == p and r["item"] == int(i) and r["cond"] == CTRL]
        if v and w:
            rows.append((t["dC"], float(np.mean(v)) - float(np.mean(w))))
    dC = np.array([x[0] for x in rows]); da = np.array([x[1] for x in rows])
    corr = float(np.corrcoef(dC, da)[0, 1]) if len(rows) > 3 and dC.std() > 0 else float("nan")
    rng = np.random.default_rng(0)
    perm = [float(np.corrcoef(rng.permutation(dC), da)[0, 1]) for _ in range(4000)]
    pval = float(np.mean(np.abs(perm) >= abs(corr)))
    print("\n[剂量相关，仅记录不作主张] corr(ΔC, Δacc) = %+.3f  置换 p ≈ %.3f" % (corr, pval))

    # 预注册判定
    print("\n预注册判定（plans/474 §四/§五）：")
    d = main_r["delta"]
    excl_item = (main_r["ci_item"][0] > 0 or main_r["ci_item"][1] < 0)
    excl_tw = (main_r["ci_twoway"][0] > 0 or main_r["ci_twoway"][1] < 0)
    h1 = (d >= 0.03) and excl_item and excl_tw
    h0 = abs(d) <= 0.015
    weak = (d >= 0.025) and not (excl_item and excl_tw)
    sens_ok = all((x["delta"] > 0) == (d > 0) for x in (s1, s2))
    print("  H1（Δ≥+0.03 且两口径 CI 均不含 0）：%s" % ("✅ 成立" if h1 else "❌"))
    print("  H0（|Δ|≤0.015）：%s" % ("✅ 成立" if h0 else "❌"))
    print("  方向符合但功效不足（Δ≥+0.025 且 CI 含 0，MDE≈%.3f）：%s" % (MDE, "⚠️ 是" if weak else "否"))
    print("  CI：篇 %s / 双向 %s ⇒ 不含 0 分别 %s / %s"
          % (main_r["ci_item"], main_r["ci_twoway"], excl_item, excl_tw))
    print("  两项敏感性同号：%s（若不一致按预注册以「未成立」报）" % ("✅" if sens_ok else "❌"))
    print("  顺序分裂同号且都≥+0.03：%s" % ("✅" if (same_sign and both_ge003) else "❌（预注册：判未成立）"))

    if h1 and sens_ok and same_sign:
        verdict = "H1 成立：支撑结构是关键 ⇒ 本研结论重述为「孤立比喻效应」，与 Quinn 2026 合并"
    elif h0:
        verdict = "H0：数量/有无才是关键 ⇒ 支撑结构在中文 2AFC 上不迁移，记范围限制"
    elif weak:
        verdict = "方向符合但功效不足（MDE≈0.037），不称成立"
    else:
        verdict = "部分/未定：报点估计与 CI，不称成立"
    print("\n⇒ 结论：%s" % verdict)

    out = {"meta": {"treat": TREAT, "ctrl": CTRL, "n_call": n, "judge_model": meta.get("model"),
                    "pre_reg": "plans/474-P163预注册-孤立比喻臂-分离有无与支撑-2026-12-08.md",
                    "ci": "results/ci_canonical.json 同口径（qq_paired_boot + qq_recompute_all.twoway, n_boot=8000, seed=0）",
                    "MDE": MDE},
           "acc_orphan": round(a_t, 4), "acc_simlen": round(a_c, 4),
           "consistency_simlen_vs_p162": round(a_c - P162_SIMLEN_ACC, 4),
           "main": main_r, "sens_excl2": s1, "sens_hot": s2, "order_MH": mh, "order_HM": hm,
           "order_same_sign": bool(same_sign), "order_both_ge003": bool(both_ge003),
           "dose_corr": round(corr, 3), "dose_p": round(pval, 3),
           "criteria": {"H1": bool(h1), "H0": bool(h0), "underpowered_suggestive": bool(weak),
                        "ci_item_excludes0": bool(excl_item), "ci_twoway_excludes0": bool(excl_tw),
                        "sens_same_sign": bool(sens_ok)},
           "verdict": verdict}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
