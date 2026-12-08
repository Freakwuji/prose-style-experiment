"""P161 分析：simback vs 只拆比喻（simoff），按 plans/465 的预注册判据自动判定。

只做计算与落盘，不调用任何模型。CI 一律走 code/qq_paired_boot.py（plans/463）。

用法：python -X utf8 code/qq_a161.py
输出：results/qq_p161_summary.json + 终端报告
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

import qq_paired_boot as PB

ROOT = Path(__file__).resolve().parent.parent
PAIRS = list(PB.PAIRS_DEFAULT)


def main() -> int:
    rec = PB.load_records(ROOT / "results" / "qq_p161_abs.json")
    gen = json.loads((ROOT / "results" / "qq_p161_simoff_texts.json").read_text(encoding="utf-8"))["texts"]
    print("=== P161：simback vs 只拆比喻（simoff），n=%d ===" % len(rec))

    acc = {}
    for cond in ("simback", "simoff"):
        v = [r["correct"] for r in rec.values() if r["cond"] == cond]
        acc[cond] = float(np.mean(v))
        print("  %-8s acc %.4f (n=%d)" % (cond, acc[cond], len(v)))

    r = PB.paired_ci(rec, treat="simoff", ctrl="simback", pairs=PAIRS, seed=161)
    print()
    for p in PAIRS:
        a = np.mean([x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "simoff"])
        b = np.mean([x["correct"] for x in rec.values() if x["pair"] == p and x["cond"] == "simback"])
        print("  %s simback %.3f  simoff %.3f  Δ %+.3f" % (p, b, a, a - b))
    print("\n合并 Δ = %+.4f  正向 %d/6  95%%CI [%+.4f, %+.4f]  半宽 %.4f" % (
        r["delta"], r["n_pos"], r["ci"][0], r["ci"][1], r["half_width"]))

    # 顺序一致性
    for o in ("MH", "HM"):
        a = [x["correct"] for x in rec.values() if x["cond"] == "simoff" and x["order"] == o]
        b = [x["correct"] for x in rec.values() if x["cond"] == "simback" and x["order"] == o]
        print("  顺序 %s：simback %.3f simoff %.3f Δ %+.3f" % (o, np.mean(b), np.mean(a), np.mean(a) - np.mean(b)))

    # 剂量反应：拆掉的 C 越多，准确率回升越多？
    by: dict = {}
    for x in rec.values():
        by.setdefault((x["pair"], x["cond"], x["item"]), []).append(x["correct"])
    xs, ys = [], []
    for k, v in gen.items():
        p, i = k.split("|")
        i = int(i)
        xs.append(-v["dC"])                      # 拆掉的量（正数）
        ys.append(np.mean(by[(p, "simoff", i)]) - np.mean(by[(p, "simback", i)]))
    xs, ys = np.array(xs), np.array(ys)
    rr = float(np.corrcoef(xs, ys)[0, 1])
    rng = np.random.default_rng(161)
    cnt = 0
    for _ in range(4000):
        if abs(np.corrcoef(xs, rng.permutation(ys))[0, 1]) >= abs(rr):
            cnt += 1
    print("\n剂量：拆掉的 C 均值 %.2f；corr(拆 C 量, Δacc) = %+.3f  置换 p≈%.3f" % (xs.mean(), rr, cnt / 4000))
    print("  注意：单篇 Δacc 只有 10 次判定，噪声大 ⇒ 该相关为保守估计（plans/464 的同类限制）")

    # 预注册判定（plans/465）
    d, lo, hi = r["delta"], r["ci"][0], r["ci"][1]
    hc = d >= 0.04 and (lo > 0 or hi < 0)
    hr = abs(d) <= 0.02
    if hc:
        verdict = "H_C 成立（拆掉比喻把可判别性显著抬回去 ⇒ C 是机制）"
    elif hr:
        verdict = "H_R 成立（两臂都重写过 ⇒ P159 的效应来自重写而非 C）"
    elif 0.02 < d < 0.04:
        verdict = "中间带：部分归因，重写贡献占比 ≈ %.0f%%" % (100 * (1 - d / 0.069))
    else:
        verdict = "未落入任何预注册档（Δ=%+.4f）⇒ 按 plans/446 记不可判" % d

    print("\n预注册判定（plans/465）：")
    print("  H_C（Δ≥+0.04 且 CI 不含 0）：%s   实测 Δ=%+.4f CI[%+.4f,%+.4f]" % ("✅" if hc else "❌", d, lo, hi))
    print("  H_R（|Δ|≤0.02）：%s" % ("✅" if hr else "❌"))
    print("  ⇒ %s" % verdict)

    out = {"acc": {k: round(v, 4) for k, v in acc.items()}, "delta": r["delta"], "ci": r["ci"],
           "half_width": r["half_width"], "per_pair": r["per_pair"], "n_pos": r["n_pos"],
           "dose_corr": round(rr, 4), "dose_p": round(cnt / 4000, 4),
           "HC": bool(hc), "HR": bool(hr), "verdict": verdict}
    (ROOT / "results" / "qq_p161_summary.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 results/qq_p161_summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
