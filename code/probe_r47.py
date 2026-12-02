# -*- coding: utf-8 -*-
"""R24：探针是否对「完整度/长度」敏感 —— 整篇生成样本 vs 480 字切片。

假说：真人摘录是**长篇小说中段**（无头无尾、依赖未知前文），生成样本是**自足的千字小故事**。
若整篇喂进去「是」率抬起来，说明 R19–R21 的 0% 有一半是"切 480 字"造成的形态问题。

11 份 r44 + 6 份 r28·d + 6 份 r28·q = 23 次调用。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from mix_r42 import Q, judge_one  # noqa: E402
from pair_r27b import binom_two  # noqa: E402

OUT = ROOT / "results" / "judge_r47.json"
SKIP = {"s4r44.md"}
GROUPS = {
    "r44": (ROOT / "results" / "samples_r44", "s*r44.md"),
    "d": (ROOT / "results" / "samples_r28", "s?d.md"),
    "q": (ROOT / "results" / "samples_r28", "s?q.md"),
}


def main() -> int:
    key = next(l.strip() for l in Path(
        r"D:\My World\Study\Program Practise\marathon\whu-grabber\whu_key.txt"
    ).read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#"))
    doc = {"tag": "r47", "tier": "deepseek-flash", "question": Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") == "r47":
            doc = old
    for g, (d, pat) in GROUPS.items():
        files = sorted(p for p in d.glob(pat) if p.name not in SKIP)
        for p in files:
            k = f"{g}|{p.stem}"
            if (doc["answers"].get(k) or {}).get("ans") in ("是", "否"):
                continue
            txt = p.read_text(encoding="utf-8")
            ans = judge_one(txt, "deepseek-flash", key)
            doc["answers"][k] = {"ans": ans, "cjk": len(G.CJK.findall(txt))}
            print(f"  {k} ({doc['answers'][k]['cjk']} 汉字) → {ans}")
            OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(2.0)
    print(f"\n→ {OUT.relative_to(ROOT)}")
    print("\n=== R24 整篇生成样本的「是」率（对照：同样本的 480 字切片全为 0）===")
    for g in GROUPS:
        vals = [v["ans"] for k, v in doc["answers"].items()
                if k.startswith(g + "|") and v["ans"] in ("是", "否")]
        if vals:
            kk = sum(1 for v in vals if v == "是")
            print(f"  {g}: {kk}/{len(vals)} = {kk/len(vals):.1%}  p={binom_two(kk,len(vals)):.4f}")
    print("\n判读：整篇若显著高于 0 ⇒「切 480 字」制造了一部分 0%，协议需改；若仍为 0 ⇒ 长度/完整度不是杠杆。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
