# -*- coding: utf-8 -*-
"""按批次对比：每一轮实验的样本 vs 刘慈欣参照池基线。

207 份样本混着 10 个批次、不同目标值，把均值混在一起没有意义。
这里按批次拆开，看「哪一轮的配方离刘慈欣最近、差在哪根轴上」。

只读。输出 results/audit_batches_lc.json。
"""
import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
sys.path.insert(0, str(ROOT / "code"))

from audit_word_layer import load_reference, load_ai  # noqa: E402

KEYS = ["mean_sent_len", "sent_len_cv", "share_le12", "share_gt35",
        "para_mean_len", "quote_any_per1k", "not_but_per1k", "connective_per1k",
        "translationese_per1k", "dash_per1k"]
OUT = ROOT / "results" / "audit_batches_lc.json"


def mean(rows, k):
    xs = [r[k] for r in rows if k in r]
    return round(sum(xs) / len(xs), 3) if xs else None


def main() -> int:
    ref = load_reference()
    ai = load_ai()
    groups = defaultdict(list)
    for r in ai:
        groups[r["id"].split("/")[0]].append(r)

    ref_mean = {k: mean(ref, k) for k in KEYS}
    print(f"刘慈欣参照池 n={len(ref)}  " + "  ".join(f"{k}={ref_mean[k]}" for k in KEYS[:6]))
    print()
    hdr = f"{'批次':<14}{'n':>4}" + "".join(f"{k[:9]:>11}" for k in KEYS)
    print(hdr)
    print(f"{'刘慈欣':<14}{len(ref):>4}" + "".join(f"{ref_mean[k]:>11.2f}" for k in KEYS))

    out = {"reference": ref_mean, "batches": {}}
    for b in sorted(groups):
        rows = groups[b]
        m = {k: mean(rows, k) for k in KEYS}
        out["batches"][b] = {"n": len(rows), "mean": m}
        print(f"{b:<14}{len(rows):>4}" + "".join(f"{m[k]:>11.2f}" for k in KEYS))

    # 距离：在六轴 z 分数上算（用参照池的篇间 sd 做尺度）
    sd = {}
    for k in KEYS:
        xs = [r[k] for r in ref if k in r]
        sd[k] = st.pstdev(xs) or 1.0
    print("\n复合距离（|Δ|/sd，六轴：句长/cv/≤12/>35/段长/引号）：")
    rank = []
    for b in sorted(groups):
        m = out["batches"][b]["mean"]
        d = sum(abs(m[k] - ref_mean[k]) / sd[k] for k in KEYS[:6]) / 6
        rank.append((d, b, len(groups[b])))
        out["batches"][b]["six_axis_distance"] = round(d, 3)
    for d, b, n in sorted(rank):
        print(f"  {d:>6.3f}  {b:<14} n={n}")

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
