# -*- coding: utf-8 -*-
"""R251 语料级体检：c18b 池里「同一场景的多版本」有多少？

按 bigram Jaccard 聚类（阈值 0.5），统计簇数与每簇大小。
输出 results/c18b_dup.json

用法：python -X utf8 code/check_dup.py --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import hard_pack as HP                # noqa: E402
from cohesion import bigrams          # noqa: E402


def jac(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--thr", type=float, default=0.5)
    a = ap.parse_args()
    texts = HP.c18().get("pool_c18b", [])
    bs = [bigrams(t) for t in texts]
    n = len(texts)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(n):
        for j in range(i + 1, n):
            if jac(bs[i], bs[j]) >= a.thr:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[ri] = rj
    cl = {}
    for i in range(n):
        cl.setdefault(find(i), []).append(i)
    sizes = sorted((len(v) for v in cl.values()), reverse=True)
    dup_pairs = sum(1 for i in range(n) for j in range(i + 1, n) if jac(bs[i], bs[j]) >= a.thr)
    print("c18b 池 %d 篇｜阈值 %.2f｜簇 %d 个｜近似重复对 %d"
          % (n, a.thr, len(cl), dup_pairs))
    print("   簇大小分布：", sizes[:12], "…" if len(sizes) > 12 else "")
    print("   多版本簇数（≥2 篇）： %d" % sum(1 for s in sizes if s >= 2))
    if a.json:
        (ROOT / "results" / "c18b_dup.json").write_text(
            json.dumps({"n": n, "thr": a.thr, "clusters": len(cl),
                        "clusters_ge2": sum(1 for s in sizes if s >= 2),
                        "sizes": sizes, "dup_pairs": dup_pairs},
                       ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/c18b_dup.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
