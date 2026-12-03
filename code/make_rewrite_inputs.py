# -*- coding: utf-8 -*-
"""R286 生成端重写试验：把 12 篇机器稿交给模型改写成「人类式长句」版本。

输入：results/judge_abs_inputs.json 里 queue=machine 的 12 篇（与 R266/R272/R277 同一批）。
输出：results/rewrite_inputs.json {"items":[{rid,text}]}，供三名改写者各取 4 篇。

用法：python -X utf8 code/make_rewrite_inputs.py --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.parse_args()
    items = json.loads((ROOT / "results" / "judge_abs_inputs.json").read_text(encoding="utf-8"))["items"]
    mac = [x for x in items if x["queue"] == "machine"]
    out = [{"rid": "R%02d" % (i + 1), "src": x["aid"], "text": x["text"]} for i, x in enumerate(mac)]
    (ROOT / "results" / "rewrite_inputs.json").write_text(
        json.dumps({"items": out}, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    print("wrote %d items -> results/rewrite_inputs.json" % len(out))
    for i in range(0, len(out), 4):
        print("  批%d：%s" % (i // 4 + 1, ",".join(x["rid"] for x in out[i:i + 4])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
