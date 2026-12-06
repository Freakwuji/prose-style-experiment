"""形式合规检查：提示词要求（25–30 句 / 9–11 段 / 对话 12–18% / 六字内短句≤5 / 段末≤8字）。

用来防止"AUC 变好其实是因为写得不像要求"。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "qq_form.json"
POOL = ROOT / "results" / "pool_n19"
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT_END = re.compile(r"[。！？]+")
QUOTE = re.compile(r"[「『\"“]([^」』\"”]*)[」』\"”]")
TAGS = ["p64L_200", "p72L_200", "lean6_b2_200", "lean6_b3_200",
        "p84_cal_200", "p82_nocmp_200", "p84b_only3_200"]


def one(text: str) -> dict:
    sents = [s for s in SENT_END.split(text) if CJK.search(s)]
    paras = [p for p in text.split("\n") if CJK.search(p)]
    cjk = len(CJK.findall(text))
    dial = sum(len(CJK.findall(q)) for q in QUOTE.findall(text))
    lens = [len(CJK.findall(s)) for s in sents]
    tail = []
    for p in paras:
        ss = [s for s in SENT_END.split(p) if CJK.search(s)]
        if ss:
            tail.append(len(CJK.findall(ss[-1])))
    return dict(
        cjk=cjk, sents=len(sents), paras=len(paras),
        dial=100.0 * dial / max(cjk, 1),
        short=sum(1 for n in lens if n <= 6),
        long=sum(1 for n in lens if n >= 40),
        tail_short=100.0 * sum(1 for n in tail if n <= 8) / max(len(tail), 1),
    )


def main() -> int:
    print("%-16s %6s %6s %6s %7s %7s %6s %7s" %
          ("批", "汉字", "句数", "段数", "对话%", "短句≤6", "长句≥40", "段末≤8%"))
    res = {}
    for tag in TAGS:
        rows = [one(f.read_text(encoding="utf-8-sig")) for f in sorted((POOL / tag).glob("*.md"))]
        if not rows:
            continue
        m = {k: float(np.mean([r[k] for r in rows])) for k in rows[0]}
        res[tag] = m
        print("%-16s %6.0f %6.1f %6.1f %7.1f %7.1f %6.1f %7.0f%%"
              % (tag, m["cjk"], m["sents"], m["paras"], m["dial"],
                 m["short"], m["long"], m["tail_short"]))
    print("\n提示词要求：25–30 句 ／ 9–11 段 ／ 对话 12–18% ／ 六字内短句 ≤5 ／ 段末 ≤8 字")
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
