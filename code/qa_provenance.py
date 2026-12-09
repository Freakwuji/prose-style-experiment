# -*- coding: utf-8 -*-
"""`plans/795`：**臂的来源台账**——用**逐篇内容哈希**反查每个臂的底稿（src），
判定它是「生成臂 / 修稿臂 / 选择臂 / 重采样臂」，以及它与其他臂的**同源程度**。

动机（`A392` 纪律）：`A393` 靠 `.meta.json` 才发现两个"最佳臂"含修稿；
但 meta 只覆盖被修的篇 ⇒ 需要**内容级**证据，而不是命名猜测。

用法：
  python -X utf8 code/qa_provenance.py --scene 1 --min 60
  python -X utf8 code/qa_provenance.py --scene 1 --min 60 --dst results/qa_provenance_s1.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

POOL = os.path.join(ROOT, "results", "pool_n19")
OP_RULES = (
    (r"_c3$", "c3fix 修稿"),
    (r"_rs(_c3)?$", "重采样"),
    (r"k\d+$|kB$|_k\d", "k 选择"),
    (r"^a_human", "人类"),
)


def tag_op(tag: str) -> str:
    for pat, name in OP_RULES:
        if re.search(pat, tag):
            return name
    return "生成"


def h(p: str) -> str:
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:16]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--min", type=int, default=60)
    ap.add_argument("--dst", default="")
    a = ap.parse_args()
    pref = "s%dc" % a.scene

    arms = {}
    for tag in sorted(os.listdir(POOL)):
        d = os.path.join(POOL, tag)
        if not tag.startswith("a_") or not os.path.isdir(d):
            continue
        fs = [f for f in os.listdir(d) if re.match(r"%s\d+\.md$" % pref, f)]
        if len(fs) < a.min:
            continue
        hashes = {}
        metas = 0
        for f in fs:
            hashes[f[:-3]] = h(os.path.join(d, f))
            if os.path.exists(os.path.join(d, f + ".meta.json")):
                metas += 1
        arms[tag] = dict(n=len(fs), hashes=hashes, metas=metas, op=tag_op(tag))

    print("场景 %d：%d 个臂（n≥%d）\n" % (a.scene, len(arms), a.min))
    print("%-28s %4s ｜%-10s｜%5s｜ 最像的臂（重合篇数/占比）" % ("tag", "n", "命名推断", "meta"))
    rows = []
    for tag, info in sorted(arms.items()):
        best, bestk = None, 0
        for other, oi in arms.items():
            if other == tag:
                continue
            common = set(info["hashes"]) & set(oi["hashes"])
            k = sum(1 for i in common if info["hashes"][i] == oi["hashes"][i])
            if k > bestk:
                best, bestk = other, k
        frac = bestk / info["n"]
        rows.append(dict(tag=tag, n=info["n"], op=info["op"], metas=info["metas"],
                         src=best, src_frac=round(frac, 3), src_hits=bestk))
        print("%-28s %4d ｜%-10s｜%5d｜ %s（%d/%d = %.0f%%）" %
              (tag[:28], info["n"], info["op"], info["metas"],
               (best or "-")[:26], bestk, info["n"], 100 * frac))

    dst = a.dst or "results/qa_provenance_s%d.json" % a.scene
    with open(os.path.join(ROOT, dst), "w", encoding="utf-8") as fh:
        json.dump(dict(scene=a.scene, min=a.min, rows=rows), fh, ensure_ascii=False, indent=1)
    print("\n→", dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
