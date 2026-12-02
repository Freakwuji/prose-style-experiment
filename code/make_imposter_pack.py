# -*- coding: utf-8 -*-
"""造「伪作题包」：每题 3 段刘慈欣 + 1 段我的，问「哪一段不是刘慈欣写的」。

2A/2B 的判者在 08:01 会话跑；本脚本只**造包 + 三项自检**（不联网、不判、不打分）：
  ① 四段汉字数极差 ≤15%（长度不能成为线索）；
  ② 段内不得出现作者名（否则判者是在认名字）；
  ③ 同一题四段 10-gram 包含率 ≤10%（不许拿同一篇的近邻当四个选项）。

用法：python code/make_imposter_pack.py
产出：results/excerpts_r45/*.md、results/eval_specs/r45.json、results/eval_keys/r45.json
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

from gate_calibration import CJK, MIN_CJK, WIN  # noqa: E402

CORPUS = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
OUT_EX = ROOT / "results" / "excerpts_r45"
OUT_SPEC = ROOT / "results" / "eval_specs" / "r45.json"
OUT_KEY = ROOT / "results" / "eval_keys" / "r45.json"
BANNED = ["刘慈欣", "何夕", "王晋康", "韩松"]
ARMS = {"N6": ["samples_r36", "samples_r38"], "N6-rule": ["samples_r41"]}


def n_cjk(t: str) -> int:
    return len(CJK.findall(t))


def grams(t: str, k: int = 10) -> set[str]:
    s = re.sub(r"\s+", "", t)
    return {s[i:i + k] for i in range(len(s) - k + 1)}


def windows(n_want: int) -> list[str]:
    raw = CORPUS.read_text(encoding="utf-8", errors="ignore")
    out = []
    step = WIN
    for i in range(0, len(raw) - WIN, step):
        c = raw[i:i + WIN]
        if n_cjk(c) / WIN < MIN_CJK or c.count("\n") < 2:
            continue
        if any(b in c for b in BANNED):
            continue
        out.append(c)
    random.Random(45).shuffle(out)
    return out[:n_want]


def main() -> int:
    L = windows(240)
    if len(L) < 60:
        print("作者窗口不够")
        return 1
    mine = []
    for arm, dirs in ARMS.items():
        for d in dirs:
            for p in sorted((ROOT / "results" / d).glob("*.md")):
                mine.append((arm, p.name, p.read_text(encoding="utf-8-sig")))
    if len(mine) < 4:
        print(f"我的样本只有 {len(mine)} 份，不足以造包")
        return 1

    OUT_EX.mkdir(parents=True, exist_ok=True)
    OUT_SPEC.parent.mkdir(parents=True, exist_ok=True)
    OUT_KEY.parent.mkdir(parents=True, exist_ok=True)

    rng = random.Random(4501)
    items, key = [], []
    used_l = 0
    bad = []
    for qi in range(len(mine)):
        arm, name, text = mine[qi]
        target = n_cjk(text)
        # 我的样本先裁到同一档（800–950 已够齐，不裁）
        opts = []
        picks = []
        for _ in range(3):
            for attempt in range(40):
                w = L[used_l]
                used_l += 1
                if n_cjk(w) < target:
                    continue
                # 从窗口内截出 target 个汉字（对齐句子边界附近）
                cut = w
                while n_cjk(cut) > target:
                    cut = cut[:-1]
                if n_cjk(cut) < target * 0.95:
                    continue
                g = grams(cut)
                if any(len(g & grams(p)) > 0.1 * min(len(g), len(grams(p))) for p in picks):
                    continue
                picks.append(cut)
                break
            else:
                picks.append(L[used_l - 1])
        if len(picks) < 3:
            print(f"q{qi+1:02d} 找不到三段合格干扰项")
            return 1
        texts = picks + [text]
        labels = ["刘慈欣"] * 3 + [f"伪作-{arm}"]
        order = list(range(4))
        rng.shuffle(order)
        for pos, k in enumerate(order):
            fn = OUT_EX / f"r45_q{qi+1:02d}_{pos}.md"
            fn.write_text(texts[k].strip() + "\n", encoding="utf-8")
            opts.append({"arm": labels[k], "file": str(fn.relative_to(ROOT)).replace("\\", "/")})
        items.append({"id": f"q{qi+1:02d}", "options": opts})
        key.append({"id": f"q{qi+1:02d}", "author": labels.index("刘慈欣") if "刘慈欣" in labels else 0,
                    "answer_index": order.index(3), "arm": arm, "src": name})

    spec = {
        "tag": "r45",
        "title": "③ 2B 伪作识别（3 真 1 伪，问哪段不是刘慈欣）",
        "question": "这四段里，哪一段**不是**刘慈欣写的？",
        "n_options": 4,
        "caveats": [
            "每题 3 段刘慈欣 + 1 段本会话所写（N6 六份 / N6-rule 两份交替取用）",
            "判者选中的若是伪作段 → 该题判者识破；选中真作段 → 伪作混过",
            "chance = 25%，8 题下 ≥5 次识破 p=0.027、4 次 p=0.114（精确二项，80：01 会话算）",
        ],
        "items": items,
    }
    OUT_SPEC.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    OUT_KEY.write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")

    # 三项自检
    print(f"包已生成：{len(items)} 题，{OUT_SPEC.relative_to(ROOT)}")
    ok = True
    for it, kk in zip(items, key):
        ns = [n_cjk((ROOT / o["file"]).read_text(encoding="utf-8")) for o in it["options"]]
        spread = (max(ns) - min(ns)) / max(ns)
        names = [b for b in BANNED
                 if any(b in (ROOT / o["file"]).read_text(encoding="utf-8") for o in it["options"])]
        gs = [grams((ROOT / o["file"]).read_text(encoding="utf-8")) for o in it["options"]]
        over = max(len(gs[i] & gs[j]) / max(1, min(len(gs[i]), len(gs[j])))
                   for i in range(4) for j in range(i + 1, 4))
        flags = []
        if spread > 0.15:
            flags.append(f"长度极差 {spread:.0%}>15%")
        if names:
            flags.append(f"含作者名 {names}")
        if over > 0.10:
            flags.append(f"10-gram 重合 {over:.0%}>10%")
        if flags:
            ok = False
            bad.append((it["id"], flags))
    if ok:
        print("三项自检全部通过（长度极差 ≤15%、无作者名、10-gram ≤10%）")
    else:
        print("自检未过：")
        for i, f in bad:
            print("  ", i, f)
    print(f"答案键：{OUT_KEY.relative_to(ROOT)}（伪作位置 {[k['answer_index'] for k in key]}）")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
