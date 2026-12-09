# -*- coding: utf-8 -*-
"""P166 两个分母的并列读数（口径登记，写入 summary 供正文引用）。"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "code"))
import qq_paired_boot as PB  # noqa: E402
import qq_recompute_all as RC  # noqa: E402

REC = ROOT / "results/qq_p166_pilot_glm.json"
SUM = ROOT / "results/qq_p166_pilot_glm_summary.json"
PAIRS = ["A", "B", "C", "D", "E", "F"]


def main() -> int:
    rec = json.loads(REC.read_text(encoding="utf-8"))["records"]
    # 口径 A：剔除截断（pick == "?"）
    rec_v = {k: v for k, v in rec.items() if v.get("pick") in ("甲", "乙")}
    # 口径 B：截断计错答
    rec_a = {k: dict(v, correct=(v["correct"] if v.get("pick") in ("甲", "乙") else 0))
             for k, v in rec.items()}

    out = {}
    for tag, r in (("valid", rec_v), ("all_as_wrong", rec_a)):
        ci_item = PB.paired_ci(r, "simback", "simoff", pairs=PAIRS, n_boot=8000, seed=0)
        ci_two = RC.twoway(r, "simback", "simoff", n_boot=8000, seed=0)
        acc_b = np.mean([v["correct"] for v in r.values() if v["cond"] == "simback"])
        acc_o = np.mean([v["correct"] for v in r.values() if v["cond"] == "simoff"])
        out[tag] = {
            "n": len(r),
            "acc_treat": round(float(acc_b), 4), "acc_ctrl": round(float(acc_o), 4),
            "delta": round(float(ci_item["delta"]), 4),
            "ci_item": [round(float(x), 4) for x in ci_item["ci"]],
            "ci_twoway": [round(float(x), 4) for x in ci_two["ci"]],
        }
        print("%-13s n=%4d  acc %.4f/%.4f  Δ %+.4f 篇 [%+.4f,%+.4f] 双向 [%+.4f,%+.4f]"
              % (tag, out[tag]["n"], out[tag]["acc_treat"], out[tag]["acc_ctrl"], out[tag]["delta"],
                 *out[tag]["ci_item"], *out[tag]["ci_twoway"]))

    s = json.loads(SUM.read_text(encoding="utf-8"))
    s["two_denominators"] = out
    s["denominator_note"] = ("15 条无答案全部是 cap=2048 思考段截断（raw_head 均为 'The user is asking me to'），"
                             "且 11/15 在 MH 侧 ⇒ 非随机缺失。正文并列两个分母；两者区间都含 0，但符号相反，"
                             "故本批不得主张任何方向的点估计。")
    SUM.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s 的 two_denominators" % SUM.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
