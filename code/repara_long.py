# -*- coding: utf-8 -*-
"""R376：纯脚本补长段——只合并纯叙述的相邻段，一个字不改。

用法：python -X utf8 code/repara_long.py --src pg2 --dst pg3
判据见 plans/207z29。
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


def merge_ok(a: str, b: str, lo: int, hi: int) -> bool:
    if a.startswith("“") or b.startswith("“"):
        return False
    if a.rstrip().endswith("”") or b.rstrip().endswith("”"):
        return False
    t = n(a) + n(b)
    return lo <= t <= hi


def do_one(text: str, lo: int, hi: int, target_p90: int, min_paras: int):
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    merges = 0
    while True:
        lens = [n(p) for p in paras]
        if len(paras) <= min_paras or q(lens, 0.90) >= target_p90:
            break
        # 贪心：选合并后最长的合法对
        best, bi = -1, -1
        for i in range(len(paras) - 1):
            if merge_ok(paras[i], paras[i + 1], lo, hi):
                t = n(paras[i]) + n(paras[i + 1])
                if t > best:
                    best, bi = t, i
        if bi < 0:
            break
        paras[bi] = paras[bi] + paras[bi + 1]
        del paras[bi + 1]
        merges += 1
    return "\n\n".join(paras) + "\n", merges


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="pg2")
    ap.add_argument("--dst", default="pg3")
    ap.add_argument("--lo", type=int, default=85)
    ap.add_argument("--hi", type=int, default=160)
    ap.add_argument("--p90", type=int, default=104)
    ap.add_argument("--min-paras", type=int, default=15)
    a = ap.parse_args()
    src = ROOT / "results" / "gen_v9" / a.src
    dst = ROOT / "results" / "gen_v9" / a.dst
    dst.mkdir(parents=True, exist_ok=True)
    if (src / "entities.json").exists():
        (dst / "entities.json").write_bytes((src / "entities.json").read_bytes())
    for f in sorted(src.glob("sc*.md")):
        t = f.read_text(encoding="utf-8")
        out, m = do_one(t, a.lo, a.hi, a.p90, a.min_paras)
        same = "".join(CJK.findall(t)) == "".join(CJK.findall(out))
        punct_same = all(t.count(w) == out.count(w)
                         for w in "，。！？…—“”「」")
        (dst / f.name).write_text(out, encoding="utf-8", newline="")
        lens = [n(p) for p in out.split("\n") if p.strip()]
        print("%-5s 段 %d->%d 合并 %d  p90 %d->%d 中位 %.0f  汉字同=%s 标点同=%s" %
              (f.stem, len([p for p in t.split("\n") if p.strip()]), len(lens), m,
               q([n(p) for p in t.split("\n") if p.strip()], 0.9), q(lens, 0.9),
               statistics.median(lens), same, punct_same))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
