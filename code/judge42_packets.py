# -*- coding: utf-8 -*-
"""P3 判官复核：在 42/42 新语料上重建绝对评分输入（盲评，队列分离）。

旧 abs 结论（named overall 人 5.25 / 机 7.08，AUC .972）只建立在 12 篇旧语料上，
这里从 corpus_v2 重新抽 12 人写 + 12 机器（seed 20261204），生成两份互不交叉的
输入文件，交给两个互不知情的判官分别打分，避免同一上下文里的对比效应。

产出：
  results/judge42/in_human.json    {items:[{id,text}]}
  results/judge42/in_machine.json  同上（id 同样从 A01 起，队列只记在 key.json）
  results/judge42/key.json         id → queue
  results/judge42/prompt.md        给判官看的原文提示词（存档用，D1）

用法：python -X utf8 code/judge42_packets.py [--json]
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R = ROOT / "results"
OUT = R / "judge42"
SEED = 20261204

PROMPT = """你是中文文学编辑。下面给你 {n} 段匿名小说片段（每段约 1300 字，已去掉标题与作者）。
不要猜来源，只按文本本身打分。六个维度，每项 1–7 的整数：

  detail     细节密度：是否有具体、可感、非通用的细节
  selection  取舍：是否只写该写的，有没有堆砌
  voice      语感：句子是否有个人腔调（不是四平八稳的书面语）
  intent     意图：能不能感到作者在控制读者注意
  natural    自然度：读起来像人写的，还是像拼出来的
  overall    整体：读完你觉得这段文字的"人味"有多强

评分方向统一：**1 = 完全不像人写的，7 = 非常像人写的**。
不要给所有段相同的分数，也不要把分数集中在 4。
只输出 JSON 数组，不要解释，格式：
[{"id":"A01","detail":4,"selection":5,"voice":4,"intent":3,"natural":5,"overall":4}, ...]
"""


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--n", type=int, default=12)
    a = ap.parse_args()
    rng = random.Random(SEED + 7)
    corp = json.loads((R / "corpus_v2.json").read_text(encoding="utf-8"))
    hum = rng.sample(corp["human"], a.n)
    mac = rng.sample(corp["machine"], a.n)
    OUT.mkdir(parents=True, exist_ok=True)
    key = {}
    for queue, items in (("human", hum), ("machine", mac)):
        rows = []
        for i, it in enumerate(items, 1):
            sid = "A%02d" % i
            key[sid + "@" + queue] = queue
            rows.append({"id": sid, "text": it["text"]})
        (OUT / ("in_%s.json" % queue)).write_text(
            json.dumps({"items": rows}, ensure_ascii=False, indent=1),
            encoding="utf-8", newline="")
    (OUT / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1),
                                  encoding="utf-8", newline="")
    (OUT / "prompt.md").write_text(PROMPT.replace("{n}", str(a.n)), encoding="utf-8", newline="")
    print("== P3 判官复核输入已生成 results/judge42/")
    print("   人写 %d 段 / 机器 %d 段，编号都在 A01–A%02d，队列只记在 key.json" % (a.n, a.n, a.n))
    print("   prompt.md 已存档（供 D1 快照用）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
