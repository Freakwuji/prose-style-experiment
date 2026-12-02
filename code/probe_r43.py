# -*- coding: utf-8 -*-
"""R20：用量表探针反过来检验「类别」诊断。

三个零生成条件，各 12 项，单段问「是否出自刘慈欣已发表作品？是/否」：
  P1 t-punct   ：R10 把句号改逗号到齐平真人（逗号/句号 3.0）后的 t
  P2 t-long    ：t 三份不同题拼成 1440 汉字（测"文本更长更容易被认"）
  P3 contig-25%：连续 120 字真人开头 + 360 字 t（测"真人段落连续出现"的影响；
                 对照 R18 的交错 25% 是 3/12 = 25%）

校准表（R18）：纯伪作 0%，纯真人 75%。
判读：任一条件「是」率显著 >0 ⇒ 该操作是杠杆，类别诊断需修正；
      全部仍为 0 ⇒ 「类别不同」得到三条独立支持。
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from mix_r42 import judge_one, Q  # noqa: E402

EX27 = ROOT / "results" / "excerpts_r27b"
EX33 = ROOT / "results" / "excerpts_r33"
EX43 = ROOT / "results" / "excerpts_r43"
OUT = ROOT / "results" / "judge_r43.json"


def cjk(t: str) -> int:
    return len(G.CJK.findall(t))


def build() -> dict[str, list[Path]]:
    EX43.mkdir(parents=True, exist_ok=True)
    made: dict[str, list[Path]] = {"P1": [], "P2": [], "P3": []}
    for qn in range(1, 13):
        qid = f"q{qn:02d}"
        # P1：R10 的 t-punct（B 条件的第二项）
        src = EX33 / f"B_{qid}_1.md"
        if src.exists():
            p = EX43 / f"P1_{qid}.md"
            p.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
            made["P1"].append(p)
        # P2：三份不同题的 t 拼成 ~1440 字
        parts = []
        for k in (0, 4, 8):
            f = EX27 / f"r27b_q{(qn + k - 1) % 12 + 1:02d}_3.md"
            if f.exists():
                parts.append(f.read_text(encoding="utf-8"))
        if parts:
            p = EX43 / f"P2_{qid}.md"
            p.write_text("\n".join(parts), encoding="utf-8")
            made["P2"].append(p)
        # P3：连续 120 字真人 + 360 字 t
        real = (EX27 / f"r27b_{qid}_0.md").read_text(encoding="utf-8")
        fake = (EX27 / f"r27b_{qid}_3.md").read_text(encoding="utf-8")
        m = list(G.CJK.finditer(real))
        head = real[: m[min(120, len(m)) - 1].end()] if m else ""
        rest = []
        for s in G.SENT.split(fake):
            if not s.strip():
                continue
            rest.append(s)
            if cjk("".join(rest)) >= 360:
                break
        p = EX43 / f"P3_{qid}.md"
        p.write_text(head + "".join(rest), encoding="utf-8")
        made["P3"].append(p)
    for k, v in made.items():
        ns = [cjk(p.read_text(encoding="utf-8")) for p in v]
        print(f"  {k}: {len(v)} 份，汉字 {min(ns)}–{max(ns)}")
    return made


def main() -> int:
    made = build()
    key = next(l.strip() for l in Path(
        r"D:\My World\Study\Program Practise\marathon\whu-grabber\whu_key.txt"
    ).read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#"))
    doc = {"tag": "r43", "tier": "deepseek-flash", "question": Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") == "r43":
            doc = old
    for cond, files in made.items():
        for p in files:
            k = f"{cond}|{p.stem.split('_')[-1]}"
            if (doc["answers"].get(k) or {}).get("ans") in ("是", "否"):
                continue
            ans = judge_one(p.read_text(encoding="utf-8"), "deepseek-flash", key)
            doc["answers"][k] = {"ans": ans, "file": str(p.relative_to(ROOT))}
            print(f"  {k} → {ans}")
            OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(2.0)
    print(f"\n→ {OUT.relative_to(ROOT)}")
    print("\n=== R20 探针（校准：纯伪作 0/12，纯真人 9/12）===")
    from pair_r27b import binom_two
    for cond, label in (("P1", "标点齐平真人"), ("P2", "拼接成 1440 字"),
                        ("P3", "连续 120 字真人 + 360 字 t")):
        vals = [v["ans"] for k, v in doc["answers"].items()
                if k.startswith(cond + "|") and v["ans"] in ("是", "否")]
        if not vals:
            continue
        k = sum(1 for v in vals if v == "是")
        p = binom_two(k, len(vals))
        print(f"  {cond} {label}: {k}/{len(vals)} = {k/len(vals):.1%}  p={p:.4f}"
              f"  {'★ 有杠杆' if k >= 4 else '仍在 0 附近'}")
    print("\n对照：R18 交错 25% 真人 = 3/12 = 25%；R19 纯 t = 0/12。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
