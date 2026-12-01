# -*- coding: utf-8 -*-
"""R6b 配对盲测（机器 vs 机器）：**唯一不受 OCR 噪声污染的测法**。

为什么不接着做「四选一挑人类段」：
  v2 与 R6 的判者都把「扫描错字（云夭/茎千/城功/竟争）」当成首要依据。
  `clean()` 只能剔非汉字，错字是合法汉字，剔不掉；语料是扫描件，这条捷径**关不掉**。
  所以「能不能识破」这个问题在本语料上**无法干净地回答**——只能承认测不了。

换成能干净回答的问题：**配方有没有把文本推向作者？**
  给一段人类原文当**参照**（参照里有错字无所谓，因为它不在选项里），
  选项是**两份机器文本**（同场景、同题、同长度，只有干预不同：A 底座 vs D 两块）。
  问：哪一份在写法上更接近那段参照。随机 = 50%。
  · 判者选 D 的比例显著 >50% → 配方有效（朝向作者）
  · ≈50% → 配方没动到判者能感知的东西（与 D 停在 P99 一致）

用法：python code/make_blind_pairs.py
产出：evals/blind/pairs/q01..q04.txt ＋ _key.json
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "code"))

from metrics import n_chars                                    # noqa: E402
from make_r6_batch import SRC_DIR, clean                       # noqa: E402

RES = ROOT / "results"
OUT = ROOT / "evals" / "blind" / "pairs"
LABELS = ["甲", "乙"]
SEED = 20261204

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    rng = random.Random(SEED)
    meta = json.loads((RES / "prompts_r6" / "_meta.json").read_text(encoding="utf-8"))
    arms: dict[str, dict[str, str]] = {}
    for stem, m in meta.items():
        p = RES / "samples_r6" / f"{stem}.md"
        if p.exists():
            arms.setdefault(m["scene"], {})[m["arm"]] = clean(
                p.read_text(encoding="utf-8", errors="replace"))
    OUT.mkdir(parents=True, exist_ok=True)
    key = {}
    scenes = sorted(arms)
    for i, sid in enumerate(scenes, 1):
        a, d = arms[sid].get("A"), arms[sid].get("D")
        if not a or not d:
            print(f"!! {sid} 缺 A 或 D", file=sys.stderr)
            return 1
        human = clean((SRC_DIR / f"{sid}.txt").read_text(encoding="utf-8"))
        opts = [("A", a), ("D", d)]
        rng.shuffle(opts)
        lines = ["下面给出一段**参照**（已出版小说原文），然后是两份仿写同一场景的文本（甲、乙）。",
                 "两份长度相近、场景相同，但写法不同。",
                 "请判断：**哪一份的写法更接近参照那段**？只回答一个字：甲 / 乙。",
                 "",
                 "判定纪律：",
                 "· 只比较文体：句法长短与长短搭配、用词、叙事视角、对话写法、段落节奏、虚词密度。",
                 "· 不要因为错字、断行、标点异常而偏好或排斥任何一份（参照本身是扫描件，有错字）。",
                 "· 不得以「我认出这是某作品/某作家」为依据。",
                 "",
                 "【参照】", human, "",
                 f"【甲】", opts[0][1], "",
                 f"【乙】", opts[1][1], ""]
        (OUT / f"q{i:02d}.txt").write_text("\n".join(lines), encoding="utf-8")
        key[f"q{i:02d}"] = {"scene": sid,
                            "D_label": LABELS[[o[0] for o in opts].index("D")],
                            "A_label": LABELS[[o[0] for o in opts].index("A")],
                            "chars": {"A": n_chars(a), "D": n_chars(d), "参照": n_chars(human)}}
    (OUT / "_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(scenes)} 题配对（A 底座 vs D 两块，各配一段人类参照）→ {OUT}")
    for q, v in key.items():
        print(f"  {q} 场景 {v['scene']}：D 在 {v['D_label']}，A 在 {v['A_label']}，字数 {v['chars']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
