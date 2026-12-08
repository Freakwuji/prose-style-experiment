"""剂量率：每单位 C 的准确率变化——**必须由脚本算，不能手算**。

## 为什么单独成文件

`plans/467` 定下"剂量率不是常数"这个结论，但三个数（0.0084 / 0.0109 / 0.0046）一直是
从 Δ 与 ΔC 手算出来的，**没有任何脚本产出**。S8 对账（`code/check_paper.py`）把它标为不可溯源。
本文件补上：ΔC 从各臂的 texts JSON 实测，Δacc 从权威 CI 文件取，商即为剂量率。

用法：
    python -X utf8 code/qq_dose_rates.py
输出：
    results/dose_rates.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "dose_rates.json"

# 臂 → (texts 文件, 权威 CI 里的批次键, 说明)
ARMS = [
    ("P158", "qq_p157_addsim_texts.json", "P158", "加比喻（lean6→sim，P157 生成）"),
    ("P159", "qq_p159_simback_texts.json", "P159", "加回比喻（nosim→simback）"),
    ("P161", "qq_p161_simoff_texts.json", "P161", "只拆比喻（simback→simoff）"),
    ("P162", "qq_p162_simlen_texts.json", "P162", "加回比喻·按住篇幅（simoff→simlen）"),
]


def find_texts(name: str) -> Path | None:
    p = ROOT / "results" / name
    if p.exists():
        return p
    # 容错：按前缀在 results 下找唯一匹配
    cand = sorted((ROOT / "results").glob(name.replace(".json", "") + "*.json"))
    return cand[0] if len(cand) == 1 else None


def main() -> int:
    C = json.loads((ROOT / "results" / "ci_canonical.json").read_text(encoding="utf-8"))
    out = {"meta": {"definition": "剂量率 = Δacc / ΔC；ΔC 为 texts JSON 中 ax_new.C − ax_src.C 的均值",
                    "warning": "速率不是常数，只可报具体区间；'常数 0.011–0.015' 已撤回（plans/460）"},
           "arms": {}}
    for arm, fname, key, label in ARMS:
        p = find_texts(fname)
        if p is None:
            print("  !! %s 找不到 texts 文件（%s），跳过" % (arm, fname))
            continue
        tx = json.loads(p.read_text(encoding="utf-8"))["texts"]
        dC = [t["ax_new"]["C"] - t["ax_src"]["C"] for t in tx.values()
              if "ax_new" in t and "ax_src" in t]
        if not dC:
            print("  !! %s 无七轴数据，跳过" % arm)
            continue
        c_from = float(np.mean([t["ax_src"]["C"] for t in tx.values()]))
        c_to = float(np.mean([t["ax_new"]["C"] for t in tx.values()]))
        dc = float(np.mean(dC))
        e = C.get(key, {})
        if e.get("status") != "done":
            print("  !! %s 判官未完成，只报 ΔC" % arm)
            out["arms"][arm] = {"label": label, "texts_file": str(p.relative_to(ROOT)),
                                "dC_mean": round(dc, 3), "C_from": round(c_from, 2),
                                "C_to": round(c_to, 2), "rate": None}
            continue
        delta = e["delta"]
        rate = delta / dc if dc else float("nan")
        out["arms"][arm] = {"label": label, "texts_file": str(p.relative_to(ROOT)),
                            "n_text": len(dC), "dC_mean": round(dc, 3),
                            "C_from": round(c_from, 2), "C_to": round(c_to, 2),
                            "delta": delta, "rate": round(rate, 4),
                            "range": "C %.2f→%.2f" % (c_from, c_to)}
        print("  %s %-26s ΔC %+.3f（C %.2f→%.2f）  Δ %+.4f  剂量率 %+.4f"
              % (arm, label, dc, c_from, c_to, delta, rate))

    rates = [v["rate"] for v in out["arms"].values() if v.get("rate") is not None]
    if rates:
        out["summary"] = {"n_arms": len(rates), "rate_min": min(rates), "rate_max": max(rates),
                          "spread_ratio": round(max(abs(min(rates)), abs(max(rates))) / max(1e-9, min(abs(min(rates)), abs(max(rates)))), 2),
                          "constant_rate": False,
                          "statement": "速率相差 %.1f× ⇒ 只能分区间报，不得当作常数" % (
                              max(abs(min(rates)), abs(max(rates))) / max(1e-9, min(abs(min(rates)), abs(max(rates)))))}
        print("\n  速率范围 %+.4f ~ %+.4f，相差 %.1f× ⇒ 非常数" % (
            min(rates), max(rates), out["summary"]["spread_ratio"]))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写 %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
