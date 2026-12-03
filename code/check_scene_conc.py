# -*- coding: utf-8 -*-
"""R254 场景/人物集中度：机器池是不是「反复写同一批人物与同一间机房」。

判官 cb5 说「同场景 2–3 个近乎逐句改写的版本」，但字符 3-gram 余弦最高只有 0.10，
说明不是逐句改写，而是**同一批人物+同一类场景被反复写**。这里量化这件事：
统计每篇文本里出现的「本项目常用人物名」与「机房类场景词」，看集中度。

对照：6 本书的人类窗口用同样的词表跑一遍。

用法：python -X utf8 code/check_scene_conc.py --json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mix_dose as M                  # noqa: E402
import multi_corpus as MC             # noqa: E402

NAMES = ["林砚", "沈岚", "陈默", "方兰", "周德海", "苗青", "郑铎", "老雷", "苏晚", "顾行舟"]
SCENE = ["机柜", "机房", "磁带", "读取槽", "拷贝机", "搪瓷", "继电器", "试验序列号"]


def conc(texts, tag):
    n = len(texts)
    name_hit = [sum(1 for nm in NAMES if nm in t) for t in texts]
    scene_hit = [sum(1 for w in SCENE if w in t) for t in texts]
    any_name = sum(1 for c in name_hit if c)
    any_scene = sum(1 for c in scene_hit if c)
    print("== %s（%d 篇）" % (tag, n))
    print("   含常用人物名：%d 篇（%.0f%%）｜含机房场景词：%d 篇（%.0f%%）"
          % (any_name, 100.0 * any_name / n, any_scene, 100.0 * any_scene / n))
    top = {}
    for nm in NAMES:
        c = sum(1 for t in texts if nm in t)
        if c:
            top[nm] = c
    print("   人物出现篇数：", dict(sorted(top.items(), key=lambda x: -x[1])))
    return {"n": n, "any_name": any_name, "any_scene": any_scene, "names": top}


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    books = MC.load(20)
    hum = [t for b in sorted(books) for t in books[b]]
    mach = [m["text"] for m in M.machine_texts(M.scene_of_id())]
    out = {"machine": conc(mach, "机器池 machine_texts"), "human": conc(hum, "人类窗口 6 本书")}
    if a.json:
        (ROOT / "results" / "scene_concentration.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ results/scene_concentration.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
