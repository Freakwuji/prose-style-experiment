# -*- coding: utf-8 -*-
"""3.5‰ 警告线上被标出的真人窗口，究竟长什么样？

`plans/80` 说最高那例（刘慈欣 5.35‰「没羞没羞」）是**故意重复**，于是容易误以为
「闸门的假阳性都是作者的修辞」。这里把 560 个真人窗口里 ≥3.5‰ 的**全部**窗口的
触发点逐条列出来，看它们到底是修辞、正常叙述，还是分词口径的噪声。

用法：python -X utf8 code/probe_anad_vf_cases.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G                       # noqa: E402
import h_band as HB                         # noqa: E402
import probe_anad_axis as AX                # noqa: E402
import repetition_probe as R                # noqa: E402
from probe_anad_strict import window_texts  # noqa: E402
from probe_anad_vf import hits_vf, rate_vf  # noqa: E402

CJK = G.CJK
LIU_TXT = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
POOLS = (("刘慈欣", None, None), ("何夕", AX.HEXI, HB.load_files),
         ("王晋康", AX.WANG, HB.load_sections), ("韩松", AX.HAN, HB.load_sections))


def cases(text: str) -> list[tuple[str, str, str]]:
    """返回触发点：('≥2字'|'单字', 分句 a 尾, 分句 b 首)"""
    out = []
    for s in R.sentences(text):
        cs = R.clauses(s)
        for a, b in zip(cs, cs[1:]):
            if not a or not b:
                continue
            if not ("\u4e00" <= a[-1] <= "\u9fff"):
                continue
            best = 0
            for L in range(1, min(len(a), len(b)) + 1):
                if a[-L:] == b[:L]:
                    best = L
            if best >= 2:
                out.append(("≥2字", a[-best:], b[:best]))
            elif best == 1 and b[0] == a[-1]:
                out.append(("单字", a[-1], b[:2]))
    return out


def main() -> int:
    found = []
    for nm, d, loader in POOLS:
        if nm == "刘慈欣":
            txt = LIU_TXT.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        else:
            txt = "\n".join(t for _, t in loader(d))
        for w in window_texts(txt, 200 if nm == "刘慈欣" else 120):
            r = rate_vf(w)
            if r >= 3.5:
                found.append((r, nm, w))

    found.sort(reverse=True, key=lambda x: x[0])
    print("真人窗口 ≥3.5‰ 共 %d 个（560 窗里）\n" % len(found))
    records = []
    for r, nm, w in found:
        cs = cases(w)
        kinds = {}
        for k, _, _ in cs:
            kinds[k] = kinds.get(k, 0) + 1
        print("【%.2f‰｜%s｜%d 处】%s" % (r, nm, len(cs), w.replace("\n", " ")[:70] + "…"))
        for k, a, b in cs[:6]:
            print("     %-4s %s ‖ %s" % (k, a, b))
        print()
        records.append({"rate": round(r, 2), "pool": nm, "hits": len(cs), "kinds": kinds,
                        "pairs": [[k, a, b] for k, a, b in cs[:10]]})

    single = sum(1 for x in records for p in x["pairs"] if p[0] == "单字")
    multi = sum(1 for x in records for p in x["pairs"] if p[0] == "≥2字")
    print("触发点合计：≥2 字 %d 处、单字 %d 处" % (multi, single))
    print("读法：若多为「单字且是虚词/代词」（如 的‖的、他‖他），说明假阳性主要来自虚词邻接，")
    print("      应把「单字命中」限制为实词；若多为 ≥2 字的实词重复，则属真人正常的承接写法，只能靠人看。")

    (ROOT / "results" / "anad_vf_cases.json").write_text(
        json.dumps({"n": len(records), "records": records}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("\n→ results/anad_vf_cases.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
