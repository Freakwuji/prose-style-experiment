# -*- coding: utf-8 -*-
"""R9 · G 臂 = F 块 + **段落级重构**。

依据 `plans/14` §六「下一轮该做什么」：段数是唯一一个
**人类 Q0 中位 6（P10 3 / P90 13）、何夕 9，而我全程 10–30**、
且三位判者三次点名、我却从未真正管住的量。
前几轮的段数禁令失败原因是**判据落在「一句一段」这个描述上**，没有给数字边界。
G 块改用数量契约：段数、每段字数都给区间。

用法：python code/make_r9_batch.py
产出：results/prompts_r9/{s1..s4}g.txt ＋ _meta.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from make_r1_batch import BASE as BASE_R1, SCENE as SCENE_R1     # noqa: E402
from make_r7_batch import E_BLOCK                                  # noqa: E402
from make_r8_batch import F_BLOCK                                  # noqa: E402

RES = ROOT / "results"
PROMPT_DIR = RES / "prompts_r9"
PREM = RES / "prompts_r6" / "_premises.json"

G_BLOCK = """

【段落是这个故事的单位】
整篇只分六到七段，不要更多。
每一段都要写到一百五十字以上、两百五十字以下，宁可把三件小事并进一段，也不要分开写。
不要一句一段，也不要用单句成段来强调情绪；情绪的起伏留在段内，靠句子的长短变化做出来，
不靠换段。
对话也并进段落里，不要每句台词单独占一行；只有在两个人快速交锋的时候，
才允许连着两三个短段。

"""

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    prem = json.loads(PREM.read_text(encoding="utf-8"))
    if "整篇只分六到七段" in G_BLOCK:
        pass
    PROMPT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {}
    for sid, scene in prem.items():
        stem = f"{sid}g"
        body = BASE_R1.replace(SCENE_R1, scene)
        if SCENE_R1 in body:
            raise SystemExit("!! SCENE_R1 未被替换净")
        (PROMPT_DIR / f"{stem}.txt").write_text(body + E_BLOCK + F_BLOCK + G_BLOCK,
                                                encoding="utf-8")
        meta[stem] = {"arm": "G", "scene": sid, "rep": 1}
    (PROMPT_DIR / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    total = len(BASE_R1) + len(E_BLOCK) + len(F_BLOCK) + len(G_BLOCK)
    print(f"{len(meta)} 份 G 臂提示词 → {PROMPT_DIR}（每份约 {total} 字）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
