# -*- coding: utf-8 -*-
"""配对盲测 v2：任意两臂比较（默认 E 修正版 vs A 底座），每题配一段人类参照。

用法：python code/make_blind_pairs2.py [tag] [左臂目录:左臂名] [右臂目录:右臂名]
默认：tag=r7，左=A 底座（samples_r6 A 臂），右=E 修正版（samples_r7）
产出：evals/blind/<tag>/q01..q04.txt ＋ _key.json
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
TAG = sys.argv[1] if len(sys.argv) > 1 else "r7"
LABELS = ["甲", "乙"]
SEED = 20261205

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def load_a() -> dict[str, str]:
    meta = json.loads((RES / "prompts_r6" / "_meta.json").read_text(encoding="utf-8"))
    out = {}
    for stem, m in meta.items():
        p = RES / "samples_r6" / f"{stem}.md"
        if m["arm"] == "A" and p.exists():
            out[m["scene"]] = clean(p.read_text(encoding="utf-8", errors="replace"))
    return out


def load_e() -> dict[str, str]:
    meta = json.loads((RES / "prompts_r7" / "_meta.json").read_text(encoding="utf-8"))
    out = {}
    for stem, m in meta.items():
        p = RES / "samples_r7" / f"{stem}.md"
        if p.exists():
            out[m["scene"]] = clean(p.read_text(encoding="utf-8", errors="replace"))
    return out


def main() -> int:
    rng = random.Random(SEED)
    a, e = load_a(), load_e()
    OUT = ROOT / "evals" / "blind" / TAG
    OUT.mkdir(parents=True, exist_ok=True)
    key, q = {}, 0
    for sid in sorted(set(a) & set(e)):
        q += 1
        human = clean((SRC_DIR / f"{sid}.txt").read_text(encoding="utf-8"))
        opts = [("A", a[sid]), ("E", e[sid])]
        rng.shuffle(opts)
        lines = ["下面给出一段**参照**（已出版小说原文），然后是两份仿写同一场景的文本（甲、乙）。",
                 "两份长度相近、场景相同，但写法不同。",
                 "请判断：**哪一份的写法更接近参照那段**？只回答一个字：甲 / 乙。",
                 "",
                 "判定纪律：",
                 "· 只比较文体：句法长短与长短搭配、段落长度与节奏、用词、叙事视角、对话写法、虚词密度、",
                 "  句尾是否成串以意象或判断收束。",
                 "· 不要因为错字、断行、标点异常而偏好或排斥任何一份（参照本身是扫描件，有错字）。",
                 "· 不得以「我认出这是某作品/某作家」为依据。",
                 "",
                 "【参照】", human, "",
                 "【甲】", opts[0][1], "",
                 "【乙】", opts[1][1], ""]
        (OUT / f"q{q:02d}.txt").write_text("\n".join(lines), encoding="utf-8")
        key[f"q{q:02d}"] = {"scene": sid,
                            "E_label": LABELS[[o[0] for o in opts].index("E")],
                            "A_label": LABELS[[o[0] for o in opts].index("A")],
                            "chars": {"A": n_chars(a[sid]), "E": n_chars(e[sid]),
                                      "参照": n_chars(human)}}
    (OUT / "_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{q} 题（E 修正版 vs A 底座，各配人类参照）→ {OUT}")
    for k, v in key.items():
        print(f"  {k} 场景 {v['scene']}：E 在 {v['E_label']}，A 在 {v['A_label']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
