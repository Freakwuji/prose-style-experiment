# -*- coding: utf-8 -*-
"""R377：补长段 v2——选"最接近 TARGET 的合法对"，**按全池 p90 判停**。

用法：python -X utf8 code/repara_long2.py --src pg2 --dst pg4
判据见 plans/207z31。
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


def n(s: str) -> int:
    return len(CJK.findall(s))


def q(v: list[int], p: float) -> int:
    v = sorted(v)
    return v[min(len(v) - 1, int((len(v) - 1) * p))]


def legal(a: str, b: str, lo: int, hi: int) -> bool:
    if a.startswith("“") or b.startswith("“"):
        return False
    if a.rstrip().endswith("”") or b.rstrip().endswith("”"):
        return False
    return lo <= n(a) + n(b) <= hi


def setup(text: str) -> list[str]:
    return [p.strip() for p in text.split("\n") if p.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="pg2")
    ap.add_argument("--dst", default="pg4")
    ap.add_argument("--lo", type=int, default=85)
    ap.add_argument("--hi", type=int, default=160)
    ap.add_argument("--target", type=int, default=110)
    ap.add_argument("--p90lo", type=int, default=95)
    ap.add_argument("--p90hi", type=int, default=115)
    ap.add_argument("--min-paras", type=int, default=15)
    a = ap.parse_args()
    src = ROOT / "results" / "gen_v9" / a.src
    dst = ROOT / "results" / "gen_v9" / a.dst
    dst.mkdir(parents=True, exist_ok=True)
    if (src / "entities.json").exists():
        (dst / "entities.json").write_bytes((src / "entities.json").read_bytes())

    files = sorted(src.glob("sc*.md"))
    texts = {f.name: setup(f.read_text(encoding="utf-8")) for f in files}
    total_merges = 0

    while True:
        pooled = [n(p) for ps in texts.values() for p in ps]
        cur = q(pooled, 0.90)
        if a.p90lo <= cur <= a.p90hi:
            break
        # 全池里找一个"合并后最接近 target"的合法对（跨件也允许，但只在件内合并）
        best, bn, bp = None, None, 10 ** 9
        for name, ps in texts.items():
            if len(ps) <= a.min_paras:
                continue
            for i in range(len(ps) - 1):
                if not legal(ps[i], ps[i + 1], a.lo, a.hi):
                    continue
                d = abs(n(ps[i]) + n(ps[i + 1]) - a.target)
                if d < bp:
                    best, bn, bp = i, name, d
        if best is None:
            break
        ps = texts[bn]
        ps[best] = ps[best] + ps[best + 1]
        del ps[best + 1]
        total_merges += 1

    for f in files:
        ps = texts[f.name]
        out = "\n\n".join(ps) + "\n"
        t = f.read_text(encoding="utf-8")
        (dst / f.name).write_text(out, encoding="utf-8", newline="")

    pooled_after = [n(p) for ps in texts.values() for p in ps]
    for f in files:
        ps = texts[f.name]
        print("%-5s 段 %d  p90 %d 中位 %.0f" % (f.stem, len(ps), q([n(p) for p in ps], 0.9),
                                              statistics.median([n(p) for p in ps])))
    print("全池 p90 %d -> %d 中位 %.0f 总合并 %d" %
          (q([n(p) for ps in texts.values() for p in ps], 0.9) and cur,
           q(pooled_after, 0.9), statistics.median(pooled_after), total_merges))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
