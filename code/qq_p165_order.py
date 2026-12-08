# -*- coding: utf-8 -*-
"""P165（qwen-flash 第二判官试点）的顺序拆分读数。

为什么单独一个脚本：正文 §3.6 要报「两臂准确率随顺序翻转、而乙率几乎不变」，
这几个数是派生量，必须由脚本从 records 现算并落盘，正文只许引用 JSON。

输出：results/qq_p165_order.json
"""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "qq_p165_pilot_qwenflash.json"
OUT = ROOT / "results" / "qq_p165_order.json"


def main():
    rec = json.load(SRC.open(encoding="utf-8"))["records"]
    cells = defaultdict(list)
    for v in rec.values():
        cells[(v["cond"], v["order"])].append(v)

    out = {"meta": {"src": SRC.name, "n_all": len(rec), "note": "顺序拆分：乙率与准确率"}}
    for (cond, order), rows in sorted(cells.items()):
        n = len(rows)
        yi = sum(1 for r in rows if r["pick"] == "乙")
        ok = sum(1 for r in rows if r["correct"])
        out["%s|%s" % (cond, order)] = {
            "n": n,
            "p_yi": round(yi / n, 4),
            "acc": round(ok / n, 4),
        }

    # 合并层：两臂准确率（与 summary 对齐，用作自检）
    acc = {}
    for cond in sorted({c for c, _ in cells}):
        tot = sum(1 for (c, o), rows in cells.items() if c == cond for r in rows if r["correct"])
        n = sum(len(rows) for (c, o), rows in cells.items() if c == cond)
        acc[cond] = round(tot / n, 4)
    out["checks"] = {"acc": acc, "delta": round(acc["simoff"] - acc["simback"], 4)}

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
