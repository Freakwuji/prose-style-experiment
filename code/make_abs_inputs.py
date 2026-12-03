# -*- coding: utf-8 -*-
"""R262/R263 绝对评分输入：12 篇人写窗口 + 12 篇机器稿，两个版本（原名 / 匿名）。

绝对模式不配对，因此没有「哪段更像人写」的位置问题；但它仍可能靠记忆/世界身份给分，
所以再做一份**匿名版**：把两边的人名统一替换成占位名，机房类场景词也替换成中性词，
看人机分差是否还在。

输出：
  results/judge_abs_inputs.json  （原名版）
  results/judge_abs_anon.json    （匿名版）
两者 items 顺序一致，aid 相同，便于逐项对照。

用法：python -X utf8 code/make_abs_inputs.py --json
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import mix_dose as M                  # noqa: E402
import multi_corpus as MC             # noqa: E402
from cohesion import hz, split_sents  # noqa: E402

SEED = 20261204
NAMES = ["克莱恩", "邓肯", "颜冬", "李火旺", "王崎", "奥黛丽", "莫里斯", "戴里克",
         "林砚", "沈岚", "陈默", "方兰", "周德海", "郑铎", "老雷", "苗青", "楚光", "殷方"]
SCENE = {"机柜": "柜子", "机房": "房间", "磁带": "带子", "读取槽": "插口",
         "拷贝机": "机器", "搪瓷缸": "杯子", "继电器": "开关", "试验序列号": "编号"}


def cut(t: str, target: int = 480) -> str:
    out, n = [], 0
    for s in split_sents(t):
        k = len(hz(s))
        if n + k > target and n > 0:
            break
        out.append(s)
        n += k
    return "".join(out)


def anon(t: str) -> str:
    for i, nm in enumerate(NAMES):
        t = t.replace(nm, "某人" if i % 3 == 0 else ("阿甲" if i % 3 == 1 else "阿乙"))
    for a, b in SCENE.items():
        t = t.replace(a, b)
    return t


def opening_key(t: str) -> str:
    ss = split_sents(t)
    s = ss[0] if ss else t
    s = re.sub("[0-9０-９一二三四五六七八九十百千零]+", "#", s)
    s = re.sub("[，。！？、；：\\s]", "", s)
    return s[:12]


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.parse_args()
    rng = random.Random(SEED)
    books = MC.load(20)
    hum = []
    for b in sorted(books):
        for t in books[b]:
            h = cut(t)
            if len(hz(h)) >= 420:
                hum.append(h)
    rng.shuffle(hum)
    hum = hum[:12]

    seen, mach = {}, []
    for m in M.machine_texts(M.scene_of_id()):
        t = cut(m["text"])
        k = opening_key(t)
        if k in seen or len(hz(t)) < 380:
            continue
        seen[k] = True
        mach.append(t)
        if len(mach) >= 12:
            break

    items = [{"aid": "P%02d" % (i + 1), "text": t, "queue": "human"} for i, t in enumerate(hum)]
    items += [{"aid": "P%02d" % (i + 13), "text": t, "queue": "machine"} for i, t in enumerate(mach)]
    rng.shuffle(items)

    (ROOT / "results" / "judge_abs_inputs.json").write_text(
        json.dumps({"items": [{"aid": x["aid"], "text": x["text"], "queue": x["queue"]} for x in items]},
                   ensure_ascii=False, indent=1), encoding="utf-8", newline="")
    (ROOT / "results" / "judge_abs_anon.json").write_text(
        json.dumps({"items": [{"aid": x["aid"], "text": anon(x["text"]), "queue": x["queue"]}
                              for x in items]}, ensure_ascii=False, indent=1),
        encoding="utf-8", newline="")
    print("wrote 24 items × 2 版本 -> results/judge_abs_inputs.json / judge_abs_anon.json")
    print("   人写 %d｜机器 %d" % (sum(1 for x in items if x["queue"] == "human"),
                                  sum(1 for x in items if x["queue"] == "machine")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
