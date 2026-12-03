# -*- coding: utf-8 -*-
"""R251c：开场句模板复用率（判官说的「三改同一开场」）。

做法：取每篇首句的前 8 个字做键（不够细，改用「首句去数字后的前 10 字」），
统计有多少篇共用同一开场键；另报 bigram jaccard 0.25 下的近重复对。

用法：python -X utf8 code/check_openings.py --json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mix_dose as M                  # noqa: E402
from cohesion import bigrams, split_sents  # noqa: E402


def norm(s: str) -> str:
    s = re.sub("[0-9０-９一二三四五六七八九十百千零]+", "#", s)
    s = re.sub("[，。！？、；：\\s]", "", s)
    return s[:12]


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    texts = [m["text"] for m in M.machine_texts(M.scene_of_id())]
    keys = {}
    for i, t in enumerate(texts):
        ss = split_sents(t)
        if not ss:
            continue
        keys.setdefault(norm(ss[0]), []).append(i)
    multi = {k: v for k, v in keys.items() if len(v) >= 2}
    print("machine_texts %d 篇｜不同开场键 %d｜≥2 篇共用同一开场的键 %d"
          % (len(texts), len(keys), len(multi)))
    print("   共用最多的开场：")
    for k, v in sorted(multi.items(), key=lambda x: -len(x[1]))[:5]:
        print("     %-14s %d 篇" % (k, len(v)))

    bs = [bigrams(t) for t in texts]
    n = len(texts)
    close = 0
    for i in range(n):
        for j in range(i + 1, n):
            u = len(bs[i] | bs[j])
            if u and len(bs[i] & bs[j]) / u >= 0.25:
                close += 1
    print("   bigram jaccard ≥0.25 的稿对：%d / %d" % (close, n * (n - 1) // 2))
    out = {"n": n, "opening_keys": len(keys), "shared_openings": len(multi),
           "top_shared": {k: len(v) for k, v in sorted(multi.items(), key=lambda x: -len(x[1]))[:10]},
           "close_pairs_025": close}
    if a.json:
        (ROOT / "results" / "openings.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/openings.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
