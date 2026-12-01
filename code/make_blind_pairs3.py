# -*- coding: utf-8 -*-
"""配对盲测 v3：新臂 vs 上一版，同 4 场景，各配人类参照。

与 R6b/R7/R8 同一协议（机器 vs 机器，错字只在参照里），因此可直接横向比较：
  R6b  D vs A → 选 D 1/12
  R7   E vs A → 选 E 9/12
  R8   F vs E → 选 F 6/12（50%，未检出）
  R9   G vs F → ？

用法：python code/make_blind_pairs3.py [tag] [新batch] [新arm] [旧batch] [旧arm]
  默认：r9 r9 G r8 F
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
LABELS = ["甲", "乙"]
SEED = 20261206

TAG = sys.argv[1] if len(sys.argv) > 1 else "r9"
NEW = (sys.argv[2], sys.argv[3]) if len(sys.argv) > 3 else ("r9", "G")
OLD = (sys.argv[4], sys.argv[5]) if len(sys.argv) > 5 else ("r8", "F")
OUT = ROOT / "evals" / "blind" / TAG

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def load(batch: str, arm: str) -> dict[str, str]:
    """按 _meta.json 的 arm/scene 取样本，键=场景。"""
    meta = json.loads((RES / f"prompts_{batch}" / "_meta.json").read_text(encoding="utf-8"))
    out = {}
    for stem, m in meta.items():
        if m["arm"] != arm:
            continue
        p = RES / f"samples_{batch}" / f"{stem}.md"
        if p.exists():
            out[m["scene"]] = clean(p.read_text(encoding="utf-8", errors="replace"))
    return out


def main() -> int:
    rng = random.Random(SEED)
    e, f = load(OLD[0], OLD[1]), load(NEW[0], NEW[1])
    scenes = sorted(set(e) & set(f))
    if len(scenes) != 4:
        print(f"!! 场景交集只有 {len(scenes)} 个：{scenes}", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    key = {}
    for i, sid in enumerate(scenes, 1):
        human = clean((SRC_DIR / f"{sid}.txt").read_text(encoding="utf-8"))
        opts = [(OLD[1], e[sid]), (NEW[1], f[sid])]
        rng.shuffle(opts)
        lines = ["下面给出一段**参照**（已出版小说原文），然后是两份仿写同一场景的文本（甲、乙）。",
                 "两份长度相近、场景相同，但写法不同。",
                 "请判断：**哪一份的写法更接近参照那段**？只回答一个字：甲 / 乙。",
                 "",
                 "判定纪律：",
                 "· 只比较文体：句法长短与长短搭配、段落长度与节奏、用词（尤其虚词）、叙事视角、",
                 "  对话写法、句尾是否成串以意象或判断收束。",
                 "· 不要因为错字、断行、标点异常而偏好或排斥任何一份（参照本身是扫描件，有错字）。",
                 "· 不得以「我认出这是某作品/某作家」为依据。",
                 "",
                 "【参照】", human, "",
                 "【甲】", opts[0][1], "",
                 "【乙】", opts[1][1], ""]
        (OUT / f"q{i:02d}.txt").write_text("\n".join(lines), encoding="utf-8")
        key[f"q{i:02d}"] = {"scene": sid,
                            f"{NEW[1]}_label": LABELS[[o[0] for o in opts].index(NEW[1])],
                            f"{OLD[1]}_label": LABELS[[o[0] for o in opts].index(OLD[1])],
                            "chars": {OLD[1]: n_chars(e[sid]), NEW[1]: n_chars(f[sid]),
                                      "参照": n_chars(human)}}
    KEYDIR = ROOT / "results" / "blind_keys"
    KEYDIR.mkdir(parents=True, exist_ok=True)
    (KEYDIR / f"{TAG}.json").write_text(json.dumps(key, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    print(f"4 题（F vs E，各配人类参照）→ {OUT}")
    for k, v in key.items():
        print(f"  {k} 场景 {v['scene']}：{NEW[1]} 在 {v[NEW[1]+'_label']}，{OLD[1]} 在 {v[OLD[1]+'_label']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
