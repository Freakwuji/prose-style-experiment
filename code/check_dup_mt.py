# -*- coding: utf-8 -*-
"""R251b：machine_texts（200 篇）内部的多版本聚类。

用法：python -X utf8 code/check_dup_mt.py [--thr 0.5] --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mix_dose as M                  # noqa: E402
from cohesion import bigrams          # noqa: E402


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--thr", type=float, default=0.5)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    texts = [m["text"] for m in M.machine_texts(M.scene_of_id())]
    bs = [bigrams(t) for t in texts]
    n = len(texts)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    pairs = 0
    for i in range(n):
        for j in range(i + 1, n):
            inter = len(bs[i] & bs[j])
            if not inter:
                continue
            union = len(bs[i] | bs[j])
            if union and inter / union >= a.thr:
                pairs += 1
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[ri] = rj
    cl = {}
    for i in range(n):
        cl.setdefault(find(i), []).append(i)
    sizes = sorted((len(v) for v in cl.values()), reverse=True)
    print("machine_texts %d 篇｜阈值 %.2f｜簇 %d｜≥2 篇的簇 %d｜近重复对 %d"
          % (n, a.thr, len(cl), sum(1 for s in sizes if s >= 2), pairs))
    print("   最大簇：", sizes[:10])
    out = {"n": n, "thr": a.thr, "clusters": len(cl),
           "clusters_ge2": sum(1 for s in sizes if s >= 2), "sizes": sizes, "pairs": pairs}
    if a.json:
        (ROOT / "results" / "mt_dup.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/mt_dup.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
