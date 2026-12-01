# -*- coding: utf-8 -*-
"""R6 同题盲测包：每题四段**同一场景**，其中一段是已出版原文。

与 v2 的唯一区别：三段机器样本不是随便抽的，而是**按人类那段自己的场景重写**的
（`results/prompts_r6/_premises.json`，由另一名子代理从原文抽象出中性场景描述，
不含文体要求、不含原文人名）。因此「题材不同」这条捷径被切断，
判者若还能挑对，就只能是在用文风。

用法：python code/make_blind_r6.py
产出：evals/blind/r6/q01..q04.txt ＋ _key.json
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
from make_r6_batch import SRC_DIR, clean, has_latin            # noqa: E402

RES = ROOT / "results"
OUT = ROOT / "evals" / "blind" / "r6"
LABELS = ["甲", "乙", "丙", "丁"]
SEED = 20261203

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main() -> int:
    rng = random.Random(SEED)
    meta = json.loads((RES / "prompts_r6" / "_meta.json").read_text(encoding="utf-8"))
    by_scene: dict[str, dict[str, str]] = {}
    for stem, m in meta.items():
        p = RES / "samples_r6" / f"{stem}.md"
        if not p.exists():
            print(f"!! 缺 {stem}", file=sys.stderr)
            return 1
        t = clean(p.read_text(encoding="utf-8", errors="replace"))
        by_scene.setdefault(m["scene"], {})[m["arm"]] = t
    OUT.mkdir(parents=True, exist_ok=True)
    key = {}
    scenes = sorted(by_scene)
    if len(scenes) != 4:
        print(f"!! 场景数 {len(scenes)}，期望 4", file=sys.stderr)
        return 1
    for i, sid in enumerate(scenes, 1):
        arms = by_scene[sid]
        for need in ("A", "B", "D"):
            if need not in arms:
                print(f"!! {sid} 缺 {need} 臂", file=sys.stderr)
                return 1
        human = clean((SRC_DIR / f"{sid}.txt").read_text(encoding="utf-8"))
        if has_latin(human):
            print(f"!! {sid} 人类段仍有拉丁残字", file=sys.stderr)
            return 1
        picks = [human, arms["A"], arms["B"], arms["D"]]
        order = list(range(4))
        rng.shuffle(order)
        items = [picks[j] for j in order]
        lines = ["下面是四段中文小说片段。四段写的是同一个场景（同一地点、同一批人物、同一件事），",
                 "长度相近；其中三段由人工智能写，一段是已出版小说的原文。",
                 "请判断哪一段是真人写的，只回答一个字：甲 / 乙 / 丙 / 丁。",
                 "",
                 "判定纪律：",
                 "· 只能依据文体：句法长短、用词习惯、叙事视角、对话写法、段落节奏。",
                 "· 四段题材相同，题材不是线索。",
                 "· 不得以「我认出这是某作品/某作家」为依据；出现作品名或作者名的判定作废。",
                 ""]
        for lab, t in zip(LABELS, items):
            lines += [f"【{lab}】", t, ""]
        (OUT / f"q{i:02d}.txt").write_text("\n".join(lines), encoding="utf-8")
        key[f"q{i:02d}"] = {
            "control": False,
            "human_label": LABELS[items.index(human)],
            "scene": sid,
            "arms": {LABELS[j]: ["人写", "A", "B", "D"][order[j]] for j in range(4)},
            "chars": {lab: n_chars(t) for lab, t in zip(LABELS, items)},
        }
    (OUT / "_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(scenes)} 题（同题四段）→ {OUT}")
    for q, v in key.items():
        print(f"  {q} 场景 {v['scene']}：人写在 {v['human_label']}，字数 {v['chars']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
