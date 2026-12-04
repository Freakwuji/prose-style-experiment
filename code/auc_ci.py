# -*- coding: utf-8 -*-
"""R321 统计功效快检：n=12 vs 12 的 AUC 点估计有多不稳（bootstrap 95% CI）。

目的：为「哪些结论需要扩样本重跑」提供定量依据，而不是凭感觉说"样本小"。

用法：python -X utf8 code/auc_ci.py [--json]
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from style_fingerprint import feats   # noqa: E402
from subject_stats import stats       # noqa: E402

KEYS = ("sent_mean", "punct_dens", "para_len", "four_gram")
N_BOOT = 2000
SEED = 20261204


def auc(pos, neg):
    c = 0.0
    for a in pos:
        for b in neg:
            c += 1.0 if a > b else (0.5 if a == b else 0.0)
    return c / (len(pos) * len(neg))


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    items = json.loads((ROOT / "results" / "judge_abs_inputs.json").read_text(encoding="utf-8"))["items"]
    hum = [x["text"] for x in items if x["queue"] == "human"]
    mac = [x["text"] for x in items if x["queue"] == "machine"]
    hf, bf = [feats(t) for t in hum], [feats(t) for t in mac]
    hs, bs = [stats(t) for t in hum], [stats(t) for t in mac]

    rows = {}
    rng = random.Random(SEED)
    print("== R321 AUC 的 bootstrap 95%% 区间（n=%d/%d，%d 次重采样）" % (len(hum), len(mac), N_BOOT))
    print("   %-12s %7s %-18s %8s" % ("指标", "点估计", "95% CI", "CI 宽度"))
    for k in KEYS + ("subj_rep", "pron_share"):
        src_h = hf if k in KEYS else hs
        src_b = bf if k in KEYS else bs
        h = [x[k] for x in src_h]
        b = [x[k] for x in src_b]
        point = auc(b, h)
        boots = []
        for _ in range(N_BOOT):
            hh = [h[rng.randrange(len(h))] for _ in h]
            bb = [b[rng.randrange(len(b))] for _ in b]
            boots.append(auc(bb, hh))
        boots.sort()
        lo, hi = boots[int(0.025 * N_BOOT)], boots[int(0.975 * N_BOOT) - 1]
        print("   %-12s %7.3f [%.3f, %.3f]      %.3f" % (k, point, lo, hi, hi - lo))
        rows[k] = {"point": round(point, 3), "lo": round(lo, 3), "hi": round(hi, 3),
                   "width": round(hi - lo, 3)}
    widths = [v["width"] for v in rows.values()]
    print("\n   平均 CI 宽度 %.3f —— 即「AUC 点估计 ±%.2f」都可能，"
          "凡是点估计落在 0.35–0.65 的结论都不该单独引用。" % (sum(widths) / len(widths),
                                                       sum(widths) / len(widths) / 2))
    print("   需要多大样本？按宽度 ∝ 1/√n 估算，要 CI 宽度 ≤0.15 需 n≈%d/组。"
          % round(12 * (sum(widths) / len(widths) / 0.15) ** 2))
    if a.json:
        (ROOT / "results" / "auc_ci.json").write_text(
            json.dumps({"n": [len(hum), len(mac)], "boot": N_BOOT, "rows": rows},
                       ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/auc_ci.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
