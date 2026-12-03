# -*- coding: utf-8 -*-
"""R238 成本模型（估算，不是账单）：按批次输入字数推 token 与费用量级。

口径：中文 1 token ≈ 1.4 字（经验值，deepseek 分词）；输出 token ≈ 30/对 + 系统开销。
单价按 V4-Flash 峰时/谷时两档给出（元/百万 token），仅作量级参考。

用法：python -X utf8 code/judge_cost_model.py --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FILES = {
    "R221-R225 绝对判分(60稿)": ROOT / "results" / "semantic_judge_inputs.json",
    "R226-R230 配对(30对)": ROOT / "results" / "judge_pair_inputs.json",
    "R231-R234 控制组(51对+复测30对)": ROOT / "results" / "judge_pair_tests.json",
    "R236 筛查(96对)": ROOT / "results" / "judge_screen_inputs.json",
}

CH_PER_TOKEN = 1.4
OUT_TOK_PER_ITEM = 30
PRICE_IN_PEAK = 1.0     # 元/百万 token（示例单价，替换为实际）
PRICE_IN_OFF = 0.5
PRICE_OUT_PEAK = 2.0
PRICE_OUT_OFF = 1.0


def chars_of(obj) -> int:
    return len(json.dumps(obj, ensure_ascii=False))


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rows = []
    total_in = total_out = 0.0
    for name, f in FILES.items():
        if not f.exists():
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        n_items = len(d.get("items") or d.get("pairs") or [])
        c = chars_of(d)
        tin = c / CH_PER_TOKEN
        tout = n_items * OUT_TOK_PER_ITEM
        total_in += tin
        total_out += tout
        rows.append({"name": name, "items": n_items, "chars": c,
                     "tok_in": round(tin), "tok_out": round(tout)})
        print("%-34s 条 %3d｜%6.1f 万字符｜≈%5.1f 万输入 token｜≈%.1f 千输出 token"
              % (name, n_items, c / 10000, tin / 10000, tout / 1000))
    peak = (total_in * PRICE_IN_PEAK + total_out * PRICE_OUT_PEAK) / 1e6
    off = (total_in * PRICE_IN_OFF + total_out * PRICE_OUT_OFF) / 1e6
    print("\n合计：≈%.1f 万输入 token、%.1f 千输出 token" % (total_in / 10000, total_out / 1000))
    print("按示例单价（峰 %.1f/%.1f、谷 %.1f/%.1f 元每百万）：峰 ≈%.2f 元｜谷 ≈%.2f 元"
          % (PRICE_IN_PEAK, PRICE_OUT_PEAK, PRICE_IN_OFF, PRICE_OUT_OFF, peak, off))
    print("⚠ 这是量级估算；真实账单看 dsh-cost-meter / token_guard_status。")
    if a.json:
        (ROOT / "results" / "judge_cost.json").write_text(
            json.dumps({"rows": rows, "tok_in": round(total_in), "tok_out": round(total_out),
                        "peak_cny": round(peak, 2), "off_cny": round(off, 2),
                        "note": "估算口径：1 token≈1.4 字；输出≈30 token/条；单价为示例"},
                       ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/judge_cost.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
