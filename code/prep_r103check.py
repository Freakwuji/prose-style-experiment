# -*- coding: utf-8 -*-
"""辅助侧：核对 R101 / h6 文本与 blind r6 src 的对应关系（只读，不做判断）。"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = {
    "r97/s1n12": ROOT / "results/samples_r97/s1n12.md",
    "r97/s2n12": ROOT / "results/samples_r97/s2n12.md",
    "h6/human_s1": ROOT / "results/eval_texts_h6/human_s1.md",
    "h6/human_s2": ROOT / "results/eval_texts_h6/human_s2.md",
    "h6/n4_s1": ROOT / "results/eval_texts_h6/n4_s1.md",
    "h6/n4_s2": ROOT / "results/eval_texts_h6/n4_s2.md",
    "h6/r101_s1": ROOT / "results/eval_texts_h6/r101_s1.md",
    "h6/r101_s2": ROOT / "results/eval_texts_h6/r101_s2.md",
    "r6/s1": ROOT / "evals/blind/r6/src/s1.txt",
    "r6/s2": ROOT / "evals/blind/r6/src/s2.txt",
    "r6/s3": ROOT / "evals/blind/r6/src/s3.txt",
    "r6/s4": ROOT / "evals/blind/r6/src/s4.txt",
}


def norm(t: str) -> str:
    return re.sub(r"[^一-鿿]", "", t)


def main() -> None:
    info = {}
    for k, p in FILES.items():
        t = p.read_text(encoding="utf-8", errors="replace")
        n = norm(t)
        info[k] = n
        print(f"{k:14s} bytes={len(t.encode('utf-8')):5d} hanzi={len(n):5d} "
              f"head={t.strip()[:24]!r}")
    print("\n-- 文本重合度（汉字集合 Jaccard / 前缀相同长度）--")
    keys = list(info)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            sa, sb = set(info[a]), set(info[b])
            j = len(sa & sb) / max(1, len(sa | sb))
            # 最长公共前缀
            pre = 0
            for x, y in zip(info[a], info[b]):
                if x != y:
                    break
                pre += 1
            if j > 0.5 or pre > 60:
                print(f"{a:12s} ~ {b:12s} jaccard={j:.3f} prefix={pre}")


if __name__ == "__main__":
    main()
