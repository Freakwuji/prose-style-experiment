# -*- coding: utf-8 -*-
"""P3b 配对判官复核：新语料上的「哪一段是人写的」两选一。

旧结论：18 对里判官选中人写 0/18（等同原文检测器，选中的总是机器稿）。
这里从 corpus_v2 重新配 12 对（一真人一机器，左右随机），生成盲态输入。

产出：
  results/pair42/pairs.json        [{id, a, b}]（左右已随机，无标签）
  results/pair42/_key.json         只在评完后看
  results/pair42/prompt.md        提示词存档（D1）

用法：python -X utf8 code/pair42_packets.py [--n 12]
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"
OUT = R / "pair42"
SEED = 20261204

PROMPT = """下面给你 12 组文本，每组两段（a / b），都是同一个题材的中文小说片段，
长度相近、都已去掉标题与作者。每对里**恰好有一段是真人写的，一段是 AI 写的**。

任务：只根据文本判断哪一段是真人写的。不要猜"谁更像文学"，要判断"谁更像人的手笔"。
对每一对给出：
  id     对号
  pick   "a" 或 "b"（你认为真人写的那一段）
  conf   1–5 的把握（1=瞎猜，5=很确定）
  why    一句理由（不超过 20 字）

只输出 JSON 数组，不要解释：
[{"id":"P01","pick":"a","conf":3,"why":"…"}, ...]
"""


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--n", type=int, default=12)
    a = ap.parse_args()
    rng = random.Random(SEED + 11)
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    hum = rng.sample(corp["human"], a.n)
    mac = rng.sample(corp["machine"], a.n)
    rng.shuffle(mac)
    OUT.mkdir(parents=True, exist_ok=True)
    rows, key = [], {}
    # 左右位置强制平衡（一半人写在 a 侧），避免"位置偏置"混进结果
    flips = [True] * (a.n // 2) + [False] * (a.n - a.n // 2)
    rng.shuffle(flips)
    for i, (h, m) in enumerate(zip(hum, mac), 1):
        pid = "P%02d" % i
        flip = flips[i - 1]
        left, right = (m["text"], h["text"]) if flip else (h["text"], m["text"])
        key[pid] = {"human_side": "a" if not flip else "b",
                    "human_cid": h["cid"], "machine_cid": m["cid"]}
        rows.append({"id": pid, "a": left, "b": right})
    (OUT / "pairs.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1),
                                    encoding="utf-8", newline="")
    (OUT / "_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1),
                                   encoding="utf-8", newline="")
    (OUT / "prompt.md").write_text(PROMPT.replace("{n}", str(a.n)), encoding="utf-8", newline="")
    print("== P3b 配对盲评输入已生成 results/pair42/（%d 对，左右已随机）" % a.n)
    print("   人写在 a 侧的对数：%d / %d" % (sum(1 for v in key.values() if v["human_side"] == "a"), a.n))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
