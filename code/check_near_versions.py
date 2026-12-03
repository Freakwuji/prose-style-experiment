# -*- coding: utf-8 -*-
"""R253 语义级近版本检测（本地无 embedding，用字符 2–4gram TF-IDF 余弦）。

判官 cb5 说池里有「同场景 2–3 个近乎逐句改写的版本」（开场只改一个词），
bigram jaccard 看不见（0/19900 ≥0.25），所以换成字符 3-gram TF-IDF 余弦再试。

用法：python -X utf8 code/check_near_versions.py --json
"""
from __future__ import annotations

import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mix_dose as M                  # noqa: E402

THRS = (0.30, 0.45, 0.60)


def grams(t: str, n: int = 3) -> Counter:
    t = "".join(ch for ch in t if not ch.isspace())
    return Counter(t[i:i + n] for i in range(len(t) - n + 1))


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    texts = [m["text"] for m in M.machine_texts(M.scene_of_id())]
    N = len(texts)
    tf = [grams(t) for t in texts]
    df = Counter()
    for c in tf:
        for g in c:
            df[g] += 1
    idf = {g: math.log(N / (1 + d)) for g, d in df.items()}
    vec = []
    for c in tf:
        v = {g: (1 + math.log(n)) * idf[g] for g, n in c.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vec.append({g: x / norm for g, x in v.items()})

    sims = []
    for i in range(N):
        for j in range(i + 1, N):
            a_, b_ = (i, j) if len(vec[i]) <= len(vec[j]) else (j, i)
            s = sum(x * vec[b_].get(g, 0.0) for g, x in vec[a_].items())
            sims.append((s, i, j))
    sims.sort(reverse=True)
    print("machine_texts %d 篇｜字符 3-gram TF-IDF 余弦" % N)
    for thr in THRS:
        cnt = sum(1 for s, _, _ in sims if s >= thr)
        print("   ≥%.2f 的稿对：%d / %d" % (thr, cnt, N * (N - 1) // 2))
    print("   最相似 5 对：")
    for s, i, j in sims[:5]:
        print("     %.3f  #%d ↔ #%d" % (s, i, j))
    out = {"n": N, "by_thr": {str(t): sum(1 for s, _, _ in sims if s >= t) for t in THRS},
           "top": [{"sim": round(s, 3), "i": i, "j": j} for s, i, j in sims[:10]]}
    if a.json:
        (ROOT / "results" / "near_versions.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/near_versions.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
