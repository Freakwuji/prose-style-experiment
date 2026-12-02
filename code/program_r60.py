# -*- coding: utf-8 -*-
"""R60：r44 提示词的规则消融（生成 2 个新臂）。

A_spec  ：只保留「具体压倒形容」+ 场景          （去掉 不许整齐 / 结尾）
A_uneven：只保留「不许整齐 + 结尾」+ 场景       （去掉 具体压倒形容）
对照：既有 r44（全部规则）与 t/c。

每个新臂生成 4 份，再各与 t 做双侧 2AFC（8 对 × 2 = 16 次），以及 A_spec vs A_uneven。
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

BASE = (ROOT / "results" / "prompts_r44" / "qual_s1.txt").read_text(encoding="utf-8")
SCENE = BASE.split("【这一版的首要目标")[0].strip()

SPEC = """【具体压倒形容】
- 每一个判断都要落在可指认的实物上：器物名、试剂名、仪器读数、文件的编号、门牌、班次。
  不要写"仪器发出细微的声响"这种，写它在响什么、多久响一次、上次坏是哪一年。
- 全段至少三处出现只有内部人才会知道的琐碎信息（某个抽屉常年锁着、某台机器的编号被漆盖住了、
  谁的值班表从来排在周二）。这些信息不需要解释，也不需要回收。
- 比喻只允许落在具体物象上，禁止「仿佛」「似乎」「像是……一样」这类通用套式；宁可不用比喻。"""

UNEVEN = """【不许整齐】
- 句子长短故意不均衡：有的句子只有四五个字，有的句子四十多字并带两三个分句，
  但不要按"四短五长"这种配比去做，让它看起来是随手的。
- 段落长度也不齐：有的段一句话，有的段五六句。
- 允许一次跑题：中间插进一句与争论无关、但是现场确实看得到的东西，然后立刻回到争论。

【结尾】
- 不要总结，不要升华，不要点题。最后一句停在一个具体的动作或物件上，并且不解释它的含义。"""

OUT = ROOT / "results" / "samples_r60"


def gen(prompt: str) -> str:
    payload = {"model": "qwen-flash", "temperature": 1, "max_tokens": 6000,
               "reasoning_effort": "none",
               "messages": [{"role": "user", "content": prompt}]}
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    for att in range(6):
        try:
            req = urllib.request.Request(P.API, data=body,
                                         headers={"Authorization": f"Bearer {P.KEY}",
                                                  "Content-Type": "application/json; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=600) as r:
                d = json.loads(r.read().decode("utf-8"))
                ch = d["choices"][0]["message"]
                return (ch.get("content") or "").strip()
        except Exception as e:                                 # noqa: BLE001
            print("   retry:", str(e)[:60])
            time.sleep(65.0 if "429" in str(e) else 5.0 * (att + 1))
    return ""


def r60(doc):
    OUT.mkdir(parents=True, exist_ok=True)
    arms = {"spec": SPEC, "uneven": UNEVEN}
    for name, extra in arms.items():
        for i in range(1, 5):
            f = OUT / f"s{i}{name}.md"
            if f.exists() and len(f.read_text(encoding="utf-8")) > 400:
                continue
            txt = gen(f"{SCENE}\n\n{extra}\n\n要求约 1200 字，一次成稿。")
            n = len(__import__("re").findall(r"[\u4e00-\u9fa5]", txt))
            print(f"  {name} s{i}: {n} 汉字")
            if n >= 600:
                f.write_text(txt, encoding="utf-8")
            time.sleep(2)
    spec = sorted(OUT.glob("s*spec.md"))
    uneven = sorted(OUT.glob("s*uneven.md"))
    print(f"\n  生成：spec {len(spec)} 份，uneven {len(uneven)} 份")
    if spec:
        P.run(doc, "R60s", P.build_pairs(spec, P.tfiles(), n_per=2, limit=8),
              {"L": P.FRAMES["L"]}, "deepseek-flash", "spec臂")
    if uneven:
        P.run(doc, "R60u", P.build_pairs(uneven, P.tfiles(), n_per=2, limit=8),
              {"L": P.FRAMES["L"]}, "deepseek-flash", "uneven臂")
    if spec and uneven:
        P.run(doc, "R60x", P.build_pairs(spec, uneven, n_per=2, limit=8),
              {"L": P.FRAMES["L"]}, "deepseek-flash", "spec臂")


if __name__ == "__main__":
    doc = P.load()
    r60(doc)
