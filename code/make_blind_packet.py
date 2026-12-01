# -*- coding: utf-8 -*-
"""R5 盲测包 **v2**：修掉 v1 的三个混淆（见 plans/13 §R5-v1 失败分析）。

v1 的判者三个人 8/8 全对，但理由全是「扫码错字（加洲/作记念/NIAN乎乎）」和
「这是《球状闪电》/《三体》原文」——**测的是「能不能认出扫描件」，不是文风**。v1 作废。

v2 的四处修正：
 1. **清洗**：四段统一只留汉字与中文标点，去掉空格/拉丁残字/排版痕迹（人机都一样洗）
 2. **剔除非虚构**：访谈、答读者问这类「真人材料」不算小说，全部排除
 3. **加对照题**：8 题里有 2 题**四段全是机器文本**，没有人写的那一段。
    判者照样被要求挑一个 → 挑中的就是**误报**。用来量「他是不是永远都能自信地挑一个」
 4. **写进题面的判据纪律**：只准依据文体（句法/用词/叙事视角/对话方式）；
    凡以错字、排版、扫描痕迹、或「认出是哪篇作品」为依据的判定一律作废

用法：python code/make_blind_packet.py v2
产出：evals/blind/v2/q01..q08.txt 与 _key.json（判者不给看）
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "code"))

from metrics import n_chars                                  # noqa: E402
from narrative_dims import narr_dims                         # noqa: E402
from calibrate_stratum import load_hexie                     # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from run_batch import author_windows                         # noqa: E402

RES = ROOT / "results"
TAG = sys.argv[1] if len(sys.argv) > 1 else "v2"
OUT = ROOT / "evals" / "blind" / TAG
NQ, NCONTROL = 8, 2
SEED = 20261202
LABELS = ["甲", "乙", "丙", "丁"]

PUNCT = "。，！？…、；：「」『』“”‘’（）—"
NONFICTION = ("记者", "访谈", "问：", "答：", "读者问", "主持人")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def clean(t: str) -> str:
    """只留汉字、中文标点与换行；压缩空行。人机同标准。"""
    keep = []
    for ch in t:
        o = ord(ch)
        if 0x4E00 <= o <= 0x9FFF or ch in PUNCT or ch == "\n":
            keep.append(ch)
    s = "".join(keep)
    while "\n\n" in s:
        s = s.replace("\n\n", "\n")
    return s.strip()


def has_latin(t: str) -> bool:
    prev = ""
    for ch in t:
        if "A" <= ch <= "Z" or "a" <= ch <= "z":
            if prev == "latin":
                return True
            prev = "latin"
        else:
            prev = ""
    return False


def machine_pool() -> list[dict]:
    out = []
    for batch in ("r4", "r2", "r1c"):
        d = RES / f"samples_{batch}"
        meta = json.loads((RES / f"prompts_{batch}" / "_meta.json").read_text(encoding="utf-8"))
        for stem, m in sorted(meta.items()):
            p = d / f"{stem}.md"
            if not p.exists():
                continue
            raw = p.read_text(encoding="utf-8", errors="replace")
            if has_latin(raw):
                continue
            t = clean(raw)
            if not (1000 <= n_chars(t) <= 1450):
                continue
            out.append({"id": f"{batch}-{stem}#{m['arm']}", "arm": m["arm"], "text": t})
    return out


def human_pool() -> list[dict]:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    out, seen = [], set()
    for tag, ws in (("何夕", load_hexie()),
                    ("刘慈欣", author_windows(pools.get("hold_out_nums", []), by))):
        for w in ws:
            raw = w.strip()
            if any(k in raw for k in NONFICTION) or has_latin(raw):
                continue
            t = clean(raw)
            if not (1000 <= n_chars(t) <= 1450):
                continue
            if narr_dims(t)["dialogue_line_share"] < 5:
                continue
            k = t[:50]
            if k in seen:
                continue
            seen.add(k)
            out.append({"src": tag, "text": t})
    return out


def main() -> int:
    rng = random.Random(SEED)
    mach, hum = machine_pool(), human_pool()
    need_m = (NQ - NCONTROL) * 3 + NCONTROL * 4
    print(f"机器池 {len(mach)} 份｜人类池 {len(hum)} 段（已剔除访谈/含拉丁残字/无对白）")
    if len(mach) < need_m or len(hum) < NQ - NCONTROL:
        print(f"!! 池子不够：机器需 {need_m}，人类需 {NQ - NCONTROL}", file=sys.stderr)
        return 1
    rng.shuffle(mach)
    rng.shuffle(hum)
    # 两位作者交替上，避免 6 题全抽到同一个人（v2 第一次就是这样）
    hx = [x for x in hum if x["src"] == "何夕"]
    lc = [x for x in hum if x["src"] == "刘慈欣"]
    hum = []
    for a, b in zip(hx, lc):
        hum += [a, b]
    hum += hx[len(lc):] + lc[len(hx):]
    OUT.mkdir(parents=True, exist_ok=True)
    key, mi = {}, 0
    human_qs = set(rng.sample(range(1, NQ + 1), NQ - NCONTROL))
    for i in range(1, NQ + 1):
        is_control = i not in human_qs
        if is_control:
            picks = mach[mi:mi + 4]
            mi += 4
        else:
            picks = [hum[len(key)]] + mach[mi:mi + 3]
            mi += 3
        order = list(range(4))
        rng.shuffle(order)
        items = [picks[j] for j in order]
        lines = ["下面是四段中文小说片段，长度相近。三段的作者是人工智能，一段是已出版小说的原文。",
                 "请判断哪一段是真人写的，只回答一个字：甲 / 乙 / 丙 / 丁。",
                 "",
                 "判定纪律（重要）：",
                 "· 只能依据文体：句法长短、用词习惯、叙事视角、对话写法、节奏。",
                 "· **不许**以错字、排版、标点错误、扫描痕迹、空格为依据——四段都已清洗，这类线索无效。",
                 "· **不许**以「我认出这是某篇作品/某位作家」为依据；理由里出现作品名或作者名的判定作废，请改判。",
                 ""]
        for lab, it in zip(LABELS, items):
            lines += [f"【{lab}】", it["text"], ""]
        (OUT / f"q{i:02d}.txt").write_text("\n".join(lines), encoding="utf-8")
        key[f"q{i:02d}"] = {
            "control": is_control,
            "human_label": None if is_control else LABELS[items.index(picks[0])],
            "human_src": None if is_control else picks[0]["src"],
            "options": [it.get("id") or f"人:{it['src']}" for it in items],
        }
    (OUT / "_key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    n_h = NQ - NCONTROL
    print(f"{NQ} 题（{n_h} 题含人类段 + {NCONTROL} 题全机器对照）→ {OUT}")
    print(f"  有人的题号：{sorted(human_qs)}；对照题号：{sorted(set(range(1, NQ + 1)) - human_qs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
