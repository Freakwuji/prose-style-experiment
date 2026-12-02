# -*- coding: utf-8 -*-
"""R23：探针测的是「文风/措辞」还是「原文记忆」？

把 12 段真刘慈欣摘录的**句子顺序打乱**（一字不增不减），再喂同一问句：
- 「是」率基本不变（≈9/12）⇒ 判者读的是措辞与文风，不依赖原文顺序（不支持"背诵"解释）；
- 「是」率显著下降 ⇒ 它认的是那一段具体原文，是记忆/引用检测，不能当文风量表。

12 次调用。
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from mix_r42 import Q, judge_one  # noqa: E402
from pair_r27b import binom_two  # noqa: E402

EX27 = ROOT / "results" / "excerpts_r27b"
EX = ROOT / "results" / "excerpts_r46"
OUT = ROOT / "results" / "judge_r46.json"


def shuffle_sents(t: str, seed: int) -> str:
    ss = [s for s in G.SENT.split(t) if s and s.strip()]
    r = random.Random(seed)
    r.shuffle(ss)
    return "".join(ss)


def main() -> int:
    EX.mkdir(parents=True, exist_ok=True)
    key = next(l.strip() for l in Path(
        r"D:\My World\Study\Program Practise\marathon\whu-grabber\whu_key.txt"
    ).read_text(encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#"))
    doc = {"tag": "r46", "tier": "deepseek-flash", "question": Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") == "r46":
            doc = old
    for qn in range(1, 13):
        qid = f"q{qn:02d}"
        k = qid
        if (doc["answers"].get(k) or {}).get("ans") in ("是", "否"):
            continue
        real = (EX27 / f"r27b_{qid}_0.md").read_text(encoding="utf-8")
        sh = shuffle_sents(real, seed=900 + qn)
        (EX / f"r46_{qid}.md").write_text(sh, encoding="utf-8")
        ans = judge_one(sh, "deepseek-flash", key)
        doc["answers"][k] = {"ans": ans, "chars": len(G.CJK.findall(sh))}
        print(f"  {k} → {ans}")
        OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(2.0)
    vals = [v["ans"] for v in doc["answers"].values() if v["ans"] in ("是", "否")]
    n, kk = len(vals), sum(1 for v in vals if v == "是")
    print(f"\n=== R23 打乱句序的真刘慈欣：{kk}/{n} = {kk/n:.1%}  p={binom_two(kk,n):.4f} ===")
    print("原位真人：9/12 = 75%；何夕 1/12、王晋康 2/12；生成臂 0%。")
    if kk >= 7:
        print("⇒ 措辞/文风驱动（顺序无关），不支持「背诵」解释。")
    elif kk <= 4:
        print("⇒ 顺序破坏后大幅下降 ⇒ 探针依赖具体原文，是记忆/引用检测，不能当文风量表。")
    else:
        print("⇒ 部分下降，两个解释都保留。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
