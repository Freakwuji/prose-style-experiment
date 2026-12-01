# -*- coding: utf-8 -*-
"""R7 修正版配方（E 臂）：把 R1/R2 的**尾部过冲**收回来，并补上判者点名的「一句一段」。

R6b 配对测（A 底座 vs D 两块）：判者 12 次里只选 D 1 次（8%，p=0.0063）。
读判者的理由，过冲点很清楚：
  · ≥60 字占比 27.3%（人类 17.6–20%）、≤6 字 21.9%（人类 7.6–11.6%）→ 「短句破碎、意象过密」
  · 一句一段（我的样本 30 段/1200 字，人类 6 段）→ 「短句成串、每句收尾带一个意象或判断」

E 块四处收紧（都用判据自己的单位写）：
  1. 段落整合：6–9 段、每段 100–220 字 → 直接对着「一句一段」
  2. 长短配比降到 5 短 / 6 长（原 7 / 9），保留「句号只放句尾」
  3. 对白压到引号字数 12–18%（原 B2 臂中位 22.4%，人类 20.3，收回带内中段）
  4. 禁「……的那X」，且一段内不许连续两句都以意象/判断收尾

用法：python code/make_r7_batch.py
产出：results/prompts_r7/{s1..s4}e.txt ＋ _meta.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from make_r1_batch import BASE as BASE_R1, SCENE as SCENE_R1     # noqa: E402

RES = ROOT / "results"
PROMPT_DIR = RES / "prompts_r7"
PREM = RES / "prompts_r6" / "_premises.json"

E_BLOCK = """

【分段与篇幅】全文 6 到 9 个自然段，每段 100 到 220 字。
不要一句一段：除了对话交替的那几处，一个自然段里要有三句以上。
段与段之间不要都用空行切开，连续推进的地方就让它连续。

【长短句配比】全文里六字以下的短句不超过 5 个；
六十字以上的长句大约 6 个；其余都写中长句。
句号只放在真正的句尾——一个长句里该用逗号、分号、破折号的地方就用它们，
不要为了让句子看起来短就到处砸句号。

【对白】有对白的地方就用引号直接写，
全文引号里的字大约占 12% 到 18%，不要超过 20%。

【这些不要写】不要写「……的那X」这种结构（例如「他说的那句话」要写成「他说过的话」或「那句话」）。
一个自然段里不要连续两句都以一个意象或一句判断收尾。
"""

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    prem = json.loads(PREM.read_text(encoding="utf-8"))
    if SCENE_R1 not in BASE_R1:
        raise SystemExit("!! BASE_R1 里找不到 SCENE_R1")
    PROMPT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {}
    for sid, scene in prem.items():
        stem = f"{sid}e"
        (PROMPT_DIR / f"{stem}.txt").write_text(
            BASE_R1.replace(SCENE_R1, scene) + E_BLOCK, encoding="utf-8")
        meta[stem] = {"arm": "E", "scene": sid, "rep": 1}
    (PROMPT_DIR / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    print(f"{len(meta)} 份 E 臂提示词 → {PROMPT_DIR}（每份约 {len(BASE_R1) + len(E_BLOCK)} 字）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
