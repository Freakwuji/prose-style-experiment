# -*- coding: utf-8 -*-
"""R366：纯脚本修段长（<60 合并 / >110 拆开），不许改字。

用法：python -X utf8 code/para_fix.py --src rs --dst rs2
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import path_check as P                      # noqa: E402

CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
LO, HI = 60, 110


def n(s: str) -> int:
    return len(CJK.findall(s))


def fix(text: str) -> tuple[str, int, int]:
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    merged = split = 0
    # 1) 太短：与邻段合并
    i = 0
    while i < len(paras):
        if n(paras[i]) < LO:
            cand = []
            if i + 1 < len(paras) and n(paras[i]) + n(paras[i + 1]) <= HI:
                cand.append(i + 1)
            if i > 0 and n(paras[i - 1]) + n(paras[i]) <= HI:
                cand.append(i - 1)
            if cand:
                j = cand[0]
                a, b = (i, j) if i < j else (j, i)
                paras[a] = paras[a] + paras[b]
                del paras[b]
                merged += 1
                i = max(0, a - 1)
                continue
        i += 1
    # 2) 太长：句末标点处对半拆
    out = []
    for p in paras:
        if n(p) <= HI:
            out.append(p)
            continue
        sents = [s for s in re.findall(r"[^。！？…]+[。！？…]*", p) if s.strip()]
        if len(sents) < 2:
            out.append(p)
            continue
        best, bestd = None, 1e9
        for k in range(1, len(sents)):
            a, b = "".join(sents[:k]), "".join(sents[k:])
            d = abs(n(a) - n(b))
            if LO <= n(a) <= HI and LO <= n(b) <= HI and d < bestd:
                best, bestd = k, d
        if best:
            out.append("".join(sents[:best]))
            out.append("".join(sents[best:]))
            split += 1
        else:
            out.append(p)          # 找不到合法切点就原样保留（此前会静默丢段）
    return "\n\n".join(out) + "\n", merged, split


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="rs")
    ap.add_argument("--dst", default="rs2")
    a = ap.parse_args()
    src = ROOT / "results" / "gen_v9" / a.src
    dst = ROOT / "results" / "gen_v9" / a.dst
    dst.mkdir(parents=True, exist_ok=True)
    ent = json.loads((src / "entities.json").read_text(encoding="utf-8"))
    (dst / "entities.json").write_text(
        json.dumps(ent, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    print("%-5s %8s %8s %6s %6s %s" % ("件", "段数", "汉字", "并", "拆", "门"))
    for f in sorted(src.glob("sc*.md")):
        t = f.read_text(encoding="utf-8")
        out, m, s = fix(t)
        (dst / f.name).write_text(out, encoding="utf-8", newline="")
        P.g.ENT = ent
        g = P.check_one(f.name, out, "A")
        print("%-5s %8d %8d %6d %6d %s" %
              (f.stem, len([x for x in out.split("\n") if x.strip()]), n(out), m, s,
               "OK" if not g["fails"] else "；".join(g["fails"][:2])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
