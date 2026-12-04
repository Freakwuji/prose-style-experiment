# -*- coding: utf-8 -*-
"""R343 阶段B 准备：从 qq_items.json 生成 3 份真人盲评 spec。

格式按 `plans/207` §六 第 1 步：
    {"tag":"qq_nq","title":"文字评读","question":"这两段里，哪一段更像是真人作家写的？",
     "pairs":[{"id":"sc1","a":{"arm":"q","file":"results/gen_v9/q/sc1.md"},
                              "b":{"arm":"nq","file":"results/gen_v9/nq/sc1.md"}}, ...]}

只生成 spec，**不部署、不生成页面**（页面走 code/make_eval_page.py，那是交界文件，
用前要在 协作/接力.md 登记）。臂名只进 spec/key，不进页面。

用法：python -X utf8 code/qq_specs.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ITEMS = ROOT / "results" / "qq_items.json"
GEN = ROOT / "results" / "gen_v9"
QUESTION = "这两段里，哪一段更像是真人作家写的？"
FORMS = ["qq_nq", "qq_rep", "qq_mid"]


def main() -> int:
    doc = json.loads(ITEMS.read_text(encoding="utf-8"))
    made = []
    for form in FORMS:
        if form not in doc["forms"]:
            print(f"!! qq_items.json 缺 {form}")
            continue
        pairs = []
        missing = []
        for it in doc["forms"][form]["items"]:
            a, b = it["a"], it["b"]
            fa = GEN / a / f"{it['id']}.md"
            fb = GEN / b / f"{it['id']}.md"
            for p in (fa, fb):
                if not p.exists():
                    missing.append(str(p.relative_to(ROOT)))
            pairs.append({"id": it["id"],
                          "a": {"arm": a, "file": str(fa.relative_to(ROOT)).replace("\\", "/")},
                          "b": {"arm": b, "file": str(fb.relative_to(ROOT)).replace("\\", "/")}})
        spec = {"tag": form, "title": "文字评读", "question": QUESTION,
                "n_options": 2, "pairs": pairs,
                "note": "同场景配对，臂名不进页面；左右由页面 uid 确定性随机"}
        out = ROOT / "results" / f"eval_spec_e_{form}.json"
        out.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
        made.append(out)
        lens = [it["cjk_a"] for it in doc["forms"][form]["items"]] + \
               [it["cjk_b"] for it in doc["forms"][form]["items"]]
        print(f"{form}: {len(pairs)} 题 ｜ 汉字 {min(lens)}–{max(lens)}（中位 "
              f"{sorted(lens)[len(lens)//2]}）｜ 甲=q 的 {sum(1 for it in doc['forms'][form]['items'] if it['a']==doc['forms'][form]['pair'][0])}/6"
              + (f"  ⚠缺文件 {len(missing)}: {missing[:3]}" if missing else "  ✓ 文件齐全"))
        print(f"   → {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
