# -*- coding: utf-8 -*-
"""R10 · H 臂 = G 块 + **把三根被压零的轴装回去**。

依据 `plans/16` §五 §六（与 Zenodo 24432833 对表）：
  · stance_density（也许/似乎/仿佛/大概…）人类 3.65–5.00 / 千字，我的全部样本 **0.00**，AUC 0.893
  · emphatic_density（？ ！ … —）人类 4.10–6.00 / 千字，我的全部样本 **0.00**，AUC 0.866
  · char_ttr 人类 0.43，我的 0.36，AUC 0.903
三根的判别力都高于我调了三轮的句长（0.652）与 D 作者所依赖的 function_density（0.604）。

预注册反向自查（`plans/16` §六）：emphatic_density > 8.0 即判过冲、本轮作废。

用法：python code/make_r10_batch.py
产出：results/prompts_r10/{s1..s4}h.txt ＋ _meta.json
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
from make_r9_batch import G_BLOCK                                  # noqa: E402

RES = ROOT / "results"
PROMPT_DIR = RES / "prompts_r10"
PREM = RES / "prompts_r6" / "_premises.json"

H_BLOCK = """

【不确定的语气要留下】
叙述里要有猜测和估量：每一千字里出现三到五处「也许」「似乎」「仿佛」「大概」「当然」「其实」这类词，
放在人物正在判断、叙述者拿不准的地方，不要集中堆在段首。
人物不知道下一步会发生什么，这种不知道要写在句子里，不要用一句断言带过。

【破折号与省略号是正常的】
破折号与省略号加起来，每一千字四到六处；用在话被截断、念头被打断、话没说完的地方。
问号和感叹号按语气该用就用，不必刻意回避。

【用字别单调】
一千字里出现的不同的汉字不少于四百二十个；不要反复用「看」「听」「想」「感觉」推进，
换成更具体、更少见的动作词。

"""

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    prem = json.loads(PREM.read_text(encoding="utf-8"))
    PROMPT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {}
    for sid, scene in prem.items():
        stem = f"{sid}h"
        body = BASE_R1.replace(SCENE_R1, scene)
        if SCENE_R1 in body:
            raise SystemExit("!! SCENE_R1 未被替换净")
        (PROMPT_DIR / f"{stem}.txt").write_text(
            body + E_BLOCK + F_BLOCK + G_BLOCK + H_BLOCK, encoding="utf-8")
        meta[stem] = {"arm": "H", "scene": sid, "rep": 1}
    (PROMPT_DIR / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                           encoding="utf-8")
    total = sum(len(x) for x in (BASE_R1, E_BLOCK, F_BLOCK, G_BLOCK, H_BLOCK))
    print(f"{len(meta)} 份 H 臂提示词 → {PROMPT_DIR}（每份约 {total} 字）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
