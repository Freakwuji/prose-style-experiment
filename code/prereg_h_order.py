# -*- coding: utf-8 -*-
"""T20：预注册 h7 的「按 O3 排序」预测（要在收票之前写下来）。

规则（单一、可判伪）：**同组两段里，O3（相邻句零实词重叠的每千句频率）低的那一边，
会被人评为「更像真人写的」。** 依据：人锚 O3 636，N13 927（plans/91、104）。

输出 results/h_order_prereg.json：逐组预测 + 生成时间 + 判据；
收票后用 code/h7_report.py 或 h7_from_pool.py 的票面算命中率与 Kendall τ。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K   # noqa: E402


def main() -> int:
    spec = json.loads((ROOT / "results" / "eval_specs" / "h7.json").read_text(encoding="utf-8"))
    keys = json.loads((ROOT / "results" / "eval_keys" / "h7.json").read_text(encoding="utf-8"))
    out = {"created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "rule": "同组中 O3 更低的一边，被选为「更像真人」的次数更多",
           "metric": "O3 = 相邻句零实词重叠 / 每千句（越低越连贯）",
           "human_ref_O3": 636.2, "n13_ref_O3": 927.4,
           "pairs": []}
    hit = 0
    for p in spec["pairs"]:
        k = keys[p["id"]]
        oa = K.rates(p["a"]["text"])["O3"]
        ob = K.rates(p["b"]["text"])["O3"]
        pred = "a" if oa < ob else "b"
        pred_arm = k[pred]
        out["pairs"].append({"id": p["id"], "a_arm": k["a"], "b_arm": k["b"],
                             "O3_a": round(oa, 1), "O3_b": round(ob, 1),
                             "predicted_more_human": pred, "predicted_arm": pred_arm,
                             "gap": round(abs(oa - ob), 1)})
        hit += 1
        print("%s  %-5s O3 %6.1f  vs  %-5s O3 %6.1f  → 预测 %s（差 %.0f）"
              % (p["id"], k["a"], oa, k["b"], ob, pred_arm, abs(oa - ob)))
    out["n_pairs"] = hit
    (ROOT / "results" / "h_order_prereg.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ results/h_order_prereg.json（%d 组；收票后算命中率与 Kendall τ）" % hit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
