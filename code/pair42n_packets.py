# -*- coding: utf-8 -*-
"""P3c 配对判官对照：把人写稿的**编排破绽**抹掉，还判得出吗？

上一轮 12/12 全中，但理由清一色是「半角标点、错字、章节标题、缩进、OCR 错」——
判官抓的是"文本来源的破绽"，不是"文风"。本脚本用归一化后的人写稿
（results/corpus_v2_norm.json：半角标点→全角、去掉章节标题行/缩进/水印）
重新配 12 对，作为对照条件。

  results/pair42n/pairs.json   归一化人写 vs 机器
  results/pair42n/_key.json    答案

用法：python -X utf8 code/pair42n_packets.py [--n 12]
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"
OUT = R / "pair42n"
SEED = 20261204
TITLE = re.compile(r"^\s*(第[0-9一二三四五六七八九十百千]+[章节回卷][^\n]{0,30}|[0-9]{1,3}[、.．][^\n]{0,20})$", re.M)


def scrub(t: str) -> str:
    t = TITLE.sub("", t)
    t = "\n".join(ln.strip() for ln in t.split("\n"))
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--n", type=int, default=12)
    a = ap.parse_args()
    rng = random.Random(SEED + 23)
    norm = json.loads((R / "corpus_v2_norm.json").read_text(encoding="utf-8"))
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    hum = rng.sample(norm["human"], a.n)
    mac = rng.sample(corp["machine"], a.n)
    rng.shuffle(mac)
    flips = [True] * (a.n // 2) + [False] * (a.n - a.n // 2)
    rng.shuffle(flips)
    OUT.mkdir(parents=True, exist_ok=True)
    rows, key = [], {}
    for i, (h, m) in enumerate(zip(hum, mac), 1):
        pid = "N%02d" % i
        ht = scrub(h["text"])
        flip = flips[i - 1]
        left, right = (m["text"], ht) if flip else (ht, m["text"])
        key[pid] = {"human_side": "a" if not flip else "b",
                    "human_cid": h["cid"], "machine_cid": m["cid"]}
        rows.append({"id": pid, "a": left, "b": right})
    (OUT / "pairs.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                    encoding="utf-8", newline="")
    (OUT / "_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1),
                                   encoding="utf-8", newline="")
    print("== P3c 对照条件配对已生成 results/pair42n/（%d 对，人写已归一化）" % a.n)
    print("   人写在 a 侧：%d/%d" % (sum(1 for v in key.values() if v["human_side"] == "a"), a.n))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
