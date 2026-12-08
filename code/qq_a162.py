"""P162 分析：simoff vs 加回比喻但长度不变（simlen），按 plans/468 的预注册判据自动判定。

只做计算与落盘，不调用任何模型。CI 一律走 code/qq_paired_boot.py，并同时给双向聚类口径（plans/466）。

用法：python -X utf8 code/qq_a162.py
输出：results/qq_p162_summary.json + 终端报告
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

import qq_paired_boot as PB

ROOT = Path(__file__).resolve().parent.parent
PAIRS = list(PB.PAIRS_DEFAULT)


def twoway(rec: dict, treat: str, ctrl: str, n_boot: int = 4000, seed: int = 1620):
    by: dict = {}
    for r in rec.values():
        by.setdefault((r["pair"], r["cond"]), {}).setdefault(r["item"], []).append(r["correct"])
    rng = np.random.default_rng(seed)
    out = np.empty(n_boot)
    for b in range(n_boot):
        tot = []
        for pi in rng.integers(0, len(PAIRS), len(PAIRS)):
            p = PAIRS[pi]
            if (p, treat) not in by or (p, ctrl) not in by:
                continue
            gt, gc = by[(p, treat)], by[(p, ctrl)]
            ks = [k for k in gt if k in gc]
            if not ks:
                continue
            sel = [ks[i] for i in rng.integers(0, len(ks), len(ks))]
            tot.append(np.mean([np.mean(gt[k]) for k in sel]) - np.mean([np.mean(gc[k]) for k in sel]))
        out[b] = np.mean(tot)
    lo, hi = np.percentile(out, [2.5, 97.5])
    return float(lo), float(hi), float((hi - lo) / 2)


def main() -> int:
    rec = PB.load_records(ROOT / "results" / "qq_p162_abs.json")
    gen = json.loads((ROOT / "results" / "qq_p162_simlen_texts.json").read_text(encoding="utf-8"))["texts"]
    print("=== P162：simoff vs 加回比喻（长度按住），n=%d ===" % len(rec))

    acc = {}
    for cond in ("simoff", "simlen"):
        v = [r["correct"] for r in rec.values() if r["cond"] == cond]
        acc[cond] = float(np.mean(v))
        print("  %-7s acc %.4f (n=%d)" % (cond, acc[cond], len(v)))

    r = PB.paired_ci(rec, treat="simlen", ctrl="simoff", pairs=PAIRS, seed=162)
    lo2, hi2, hw2 = twoway(rec, "simlen", "simoff")
    print()
    for p in PAIRS:
        a = np.mean([x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "simlen"])
        b = np.mean([x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "simoff"])
        print("  %s simoff %.3f  simlen %.3f  Δ %+.3f" % (p, b, a, a - b))
    print("\n合并 Δ = %+.4f  负向 %d/6" % (r["delta"], r["n_neg"]))
    print("  篇聚类 CI [%+.4f,%+.4f] 半宽 %.4f" % (r["ci"][0], r["ci"][1], r["half_width"]))
    print("  双向CI   CI [%+.4f,%+.4f] 半宽 %.4f  不含0=%s" % (lo2, hi2, hw2, (lo2 > 0 or hi2 < 0)))

    for o in ("MH", "HM"):
        a = [x["correct"] for x in rec.values() if x["cond"] == "simlen" and x["order"] == o]
        b = [x["correct"] for x in rec.values() if x["cond"] == "simoff" and x["order"] == o]
        print("  顺序 %s：simoff %.3f simlen %.3f Δ %+.3f" % (o, np.mean(b), np.mean(a), np.mean(a) - np.mean(b)))

    # 剂量反应（逐篇）
    by: dict = {}
    for x in rec.values():
        by.setdefault((x["pair"], x["cond"], x["item"]), []).append(x["correct"])
    xs, ys = [], []
    for k, v in gen.items():
        p, i = k.split("|")
        i = int(i)
        if (p, "simlen", i) not in by or (p, "simoff", i) not in by:
            continue
        xs.append(v["dC"])
        ys.append(np.mean(by[(p, "simlen", i)]) - np.mean(by[(p, "simoff", i)]))
    xs, ys = np.array(xs), np.array(ys)
    rr = float(np.corrcoef(xs, ys)[0, 1])
    rng = np.random.default_rng(162)
    cnt = sum(1 for _ in range(4000) if abs(np.corrcoef(xs, rng.permutation(ys))[0, 1]) >= abs(rr))
    print("\n剂量：加上的 C 均值 %+.2f；corr(加 C 量, Δacc) = %+.3f  置换 p≈%.3f" % (xs.mean(), rr, cnt / 4000))

    # 去尖峰版（C>12 的 8 篇剔除）
    hot = {k for k, v in gen.items() if v["ax_new"]["C"] > 12}
    if hot:
        sub = {k: v for k, v in rec.items()
               if "%s|%02d" % (v["pair"], v["item"]) not in hot}
        rs = PB.paired_ci(sub, treat="simlen", ctrl="simoff", pairs=PAIRS, seed=162)
        print("  去尖峰（%d 篇 C>12）后 Δ = %+.4f  CI [%+.4f,%+.4f]" % (
            len(hot), rs["delta"], rs["ci"][0], rs["ci"][1]))

    # 预注册判定（plans/468）
    d = r["delta"]
    excl = (lo2 > 0 or hi2 < 0)
    sym = d <= -0.03 and excl
    fake = abs(d) <= 0.015
    if sym:
        verdict = "C 效应确认为约 −0.035（对称）：P159 余量归长度/一般性改写"
    elif fake:
        verdict = "P161 的 +0.035 是不对称假象：C 的因果地位须下调"
    elif -0.03 < d < -0.015:
        verdict = "部分确认：对称性达成 ≈ %.0f%%" % (100 * d / -0.035)
    elif d >= 0.015:
        verdict = "异常：加比喻反而更易识别（Δ=%+.4f）⇒ 该段剂量-反应不成立" % d
    else:
        verdict = "未落入任何预注册档（Δ=%+.4f）⇒ 按 plans/446 记不可判" % d

    print("\n预注册判定（plans/468）：")
    print("  C 效应确认（Δ≤−0.03 且 CI 不含 0）：%s" % ("✅" if sym else "❌"))
    print("  P161 是不对称假象（|Δ|≤0.015）：%s" % ("✅" if fake else "❌"))
    print("  ⇒ %s" % verdict)

    out = {"acc": {k: round(v, 4) for k, v in acc.items()}, "delta": r["delta"], "ci_item": r["ci"],
           "ci_twoway": [round(lo2, 4), round(hi2, 4)], "hw_item": r["half_width"], "hw_twoway": round(hw2, 4),
           "per_pair": r["per_pair"], "n_neg": r["n_neg"],
           "dose_corr": round(rr, 4), "dose_p": round(cnt / 4000, 4),
           "sym": bool(sym), "fake": bool(fake), "verdict": verdict}
    (ROOT / "results" / "qq_p162_summary.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 results/qq_p162_summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
