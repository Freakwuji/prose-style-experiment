# -*- coding: utf-8 -*-
"""R343 阶段A 判官侧可辨认性：造 18 个配对 item（3 配对 × 6 场景）。

配对与指标距离（plans/207 §二）：
    q-nq  0.26 ｜ q-rep 0.27 ｜ q-mid 0.60

输出 results/qq_items.json：
    {"forms": {"qq_nq": {"pair": ["q","nq"], "distance": 0.26,
                         "items": [{"id": "sc1", "a": "q", "b": "nq",
                                    "text_a": "...", "text_b": "..."}]}}}

左右侧按 (form, scene) 的确定性哈希交替，臂名绝不进提示词。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

GEN = ROOT / "results" / "gen_v9"
OUT = ROOT / "results" / "qq_items.json"
SCENES = [f"sc{i}" for i in range(1, 7)]
FORMS = [("qq_nq", "q", "nq", 0.26), ("qq_rep", "q", "rep", 0.27), ("qq_mid", "q", "mid", 0.60)]
CJK = re.compile(r"[\u4e00-\u9fff]")


def read(arm: str, sc: str) -> str:
    p = GEN / arm / f"{sc}.md"
    t = p.read_text(encoding="utf-8-sig").strip()
    # 去掉可能的标题行（# 或 ##），只留正文
    lines = [ln for ln in t.splitlines() if not ln.lstrip().startswith("#")]
    return "\n".join(lines).strip()


def side(form: str, sc: str) -> int:
    """0 = 甲是 pair[0]，1 = 甲是 pair[1]。确定性、跨轮可复现。"""
    h = hashlib.md5(f"{form}|{sc}".encode()).hexdigest()
    return int(h[:2], 16) % 2


def main() -> int:
    doc = {"forms": {}}
    for form, a1, a2, dist in FORMS:
        items = []
        for sc in SCENES:
            t1, t2 = read(a1, sc), read(a2, sc)
            s = side(form, sc)
            fa, fb = (a1, a2) if s == 0 else (a2, a1)
            ta, tb = (t1, t2) if s == 0 else (t2, t1)
            items.append({"id": sc, "a": fa, "b": fb, "text_a": ta, "text_b": tb,
                          "cjk_a": len(CJK.findall(ta)), "cjk_b": len(CJK.findall(tb))})
        lens = [it["cjk_a"] for it in items] + [it["cjk_b"] for it in items]
        doc["forms"][form] = {"pair": [a1, a2], "distance": dist, "items": items,
                              "cjk_median": sorted(lens)[len(lens) // 2],
                              "cjk_range": [min(lens), max(lens)]}
        flip = sum(1 for it in items if it["a"] == a1)
        print("%-7s %-3s vs %-3s 距离 %.2f ｜ 6 场景，甲=%s 的 %d 个 ｜ 字数中位 %d（%d–%d）"
              % (form, a1, a2, dist, a1, flip, doc["forms"][form]["cjk_median"],
                 *doc["forms"][form]["cjk_range"]))
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
