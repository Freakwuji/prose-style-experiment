#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""按规则抽取锚段（C/D 臂共用），并落盘可回溯的选取记录。

规则（写死，避免人工挑选造成偏置）：
  对话锚段：引号密度最高（每千字 “ 出现次数），长度 40–400 字
  战斗锚段：动作词密度最高，长度 80–400 字
每个场景取 4 段，按在原文中的先后顺序拼接；每章最多 2 段。

注意：这条规则"最大化单一维度"，因此抽到的是作者的极端切片而非代表样本。
实测对话锚段引号密度 34.5/千字（作者整章基线 4.68 的 7.4 倍），见 docs/report.md §3.3。
"""
import json
import re
from pathlib import Path

from metrics import BOOK_DIR, book_chapters, n_chars

ACTION_WORDS = [
    "拳", "掌", "撞", "斩", "劈", "裂", "砸", "击", "扑", "闪", "退", "抓", "扯",
    "崩", "轰", "骨", "血", "刀", "剑", "枪", "捏", "踏", "压", "砸", "碎", "震",
]

SCENES = {
    "dialogue": {"name": "场景1·对话（谈判对峙）", "kind": "quote"},
    "combat": {"name": "场景2·战斗（出手救人）", "kind": "action"},
}


def score_paragraph(p: str, kind: str) -> float:
    c = n_chars(p)
    if kind == "quote":
        # 只认「长引文」：对话引号内一般 ≥6 字；中文里用引号做强调的（“有”“无”“武器”）不算
        return 100.0 * len(re.findall(r"“[^”]{6,}”", p)) / c
    hits = sum(p.count(w) for w in ACTION_WORDS)
    return 100.0 * hits / c


def pick(kind: str, limit: int = 4, min_len: int = None, max_len: int = 400):
    if min_len is None:
        min_len = 40 if kind == "quote" else 80  # 对话行普遍很短，窗口单独放宽
    cands = []
    for ch, txt in book_chapters():
        lines = txt.replace("\r\n", "\n").split("\n")
        for i, line in enumerate(lines, 1):
            p = line.strip()
            if not (min_len <= n_chars(p) <= max_len):
                continue
            if p.startswith("#") or p.startswith("["):
                continue
            s = score_paragraph(p, kind)
            # 功能纯度门槛：对话段必须含长引文，战斗段至少 2 个动作词，避免低分凑数
            if kind == "quote" and len(re.findall(r"“[^”]{6,}”", p)) < 1:
                continue
            if kind == "action" and sum(p.count(w) for w in ACTION_WORDS) < 2:
                continue
            cands.append({
                "chapter": ch,
                "line": i,
                "text": p,
                "score": round(s, 3),
                "chars": n_chars(p),
            })
    cands.sort(key=lambda x: -x["score"])
    chosen, seen_ch = [], {}
    for c in cands:  # 每章最多取 2 段，避免锚段全部来自同一章
        if seen_ch.get(c["chapter"], 0) >= 2:
            continue
        chosen.append(c)
        seen_ch[c["chapter"]] = seen_ch.get(c["chapter"], 0) + 1
        if len(chosen) == limit:
            break
    pos = {name: i for i, (name, _txt) in enumerate(book_chapters())}
    chosen.sort(key=lambda x: (pos.get(x["chapter"], 0), x["line"]))
    return chosen


def main():
    out = {}
    for key, cfg in SCENES.items():
        picked = pick(cfg["kind"])
        joined = "\n".join(p["text"] for p in picked)
        out[key] = {
            "scene": cfg["name"],
            "rule": "引号密度最高" if cfg["kind"] == "quote" else "动作词密度最高",
            "picks": [{k: p[k] for k in ("chapter", "line", "chars", "score")} for p in picked],
            "anchors_text": joined,
            "anchors_chars": n_chars(joined),
        }
    dest = Path(__file__).resolve().parent.parent / "results" / "anchors.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for k, v in out.items():
        print(f"[{k}] {v['scene']} 规则={v['rule']} 段数={len(v['picks'])} 字数={v['anchors_chars']}")
        for p in v["picks"]:
            print(f"   {p['chapter']} L{p['line']} chars={p['chars']} score={p['score']}")
    print(f"\n写入 {dest}")


if __name__ == "__main__":
    main()
