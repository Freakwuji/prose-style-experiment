# -*- coding: utf-8 -*-
"""辅助侧 R172：在人评已标注的 6 篇文本上筛查「便宜代理指标」。

人评结论（n=3，仅方向）：真人 > R101 > N4（真人 6:0 胜 R101，R101 4:2 胜 N4）。
问题：有没有**零判者调用**的客观指标，能把这三组按这个顺序排开？
若有 ⇒ 找到便宜代理的候选，值得后续扩样验证；若全都排不开 ⇒ 「没有便宜代理」本身是结论。

指标（全部确定性计算）：
  缺陷密度 A/Bs/Bc/C/Ds/Dc、细节密度(num/unit/instr/proc)、嵌入性、语料级意外度、
  句长均值与CV、对话占比、无主占比、段落数与段长、逗号密度。
判读：组均值是否满足 human > r101 > n4（严格单调），并给出各组的间距倍数。
⚠ 样本只有 2 篇/组，本节只作**假设筛选**，不作结论。
"""
from __future__ import annotations

import json
import math
import re
import statistics as st
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from aux_defects import detect  # noqa: E402
from aux_detail_density import NUM, UNIT, INSTR, PROC, CJK  # noqa: E402
from aux_r160 import embed_score  # noqa: E402

GROUPS = {
    "human": [ROOT / "results/eval_texts_h6" / f"human_s{i}.md" for i in (1, 2)],
    "r101": [ROOT / "results/eval_texts_h6" / f"r101_s{i}.md" for i in (1, 2)],
    "n4": [ROOT / "results/eval_texts_h6" / f"n4_s{i}.md" for i in (1, 2)],
}
QUOTE = re.compile(r"[“”「」\"]")
DIALOG = re.compile(r"“[^”]{2,}”")


def feats(t: str, bg: Counter, total: int, V: int) -> dict:
    h = max(len(CJK.findall(t)), 1)
    d = detect(t)
    dens = {f"def_{k}": d["n"][k] * 1000 / h for k in d["n"]}
    sents = [s for s in re.split(r"[。！？\n]+", t) if len(CJK.findall(s)) >= 2]
    lens = [len(CJK.findall(s)) for s in sents] or [0]
    hz = "".join(CJK.findall(t))
    bs = [hz[i:i + 2] for i in range(len(hz) - 1)] or ["xx"]
    surprisal = sum(-math.log2((bg.get(b, 0) + 1) / (total + V)) for b in bs) / len(bs)
    paras = [p for p in t.split("\n") if p.strip()]
    detail = {k: 1000 * len(p.findall(t)) / h for k, p in
              (("num", NUM), ("unit", UNIT), ("instr", INSTR), ("proc", PROC))}
    return {
        **dens,
        **{f"det_{k}": v for k, v in detail.items()},
        "embed": embed_score(t)[0],
        "surprisal": surprisal,
        "sent_len": st.mean(lens),
        "sent_cv": (st.pstdev(lens) / st.mean(lens)) if len(lens) >= 4 and st.mean(lens) else float("nan"),
        "dialogue_ratio": len(CJK.findall("".join(DIALOG.findall(t)))) / h,
        "para_n": len(paras),
        "para_len": st.mean([len(CJK.findall(p)) for p in paras]) if paras else 0,
        "comma": 1000 * t.count("，") / h,
    }


def main() -> None:
    src = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    hz = "".join(CJK.findall(src.read_text(encoding="utf-8", errors="replace")))
    bg = Counter(hz[i:i + 2] for i in range(len(hz) - 1))
    total, V = sum(bg.values()), len(bg)

    per = {}
    for g, files in GROUPS.items():
        rows = [feats(p.read_text(encoding="utf-8"), bg, total, V) for p in files if p.exists()]
        per[g] = {k: st.mean([r[k] for r in rows]) for k in rows[0]}
    keys = list(per["human"].keys())
    print(f"{'指标':16s} {'human':>8s} {'r101':>8s} {'n4':>8s}  人评顺序 倍数(h/r101)")
    mono, other = [], []
    for k in keys:
        a, b, c = per["human"][k], per["r101"][k], per["n4"][k]
        ok = a > b > c if not (isinstance(a, float) and math.isnan(a)) else False
        r = (a / b) if b else float("inf")
        print(f"{k:16s} {a:8.3f} {b:8.3f} {c:8.3f}  {'✅ 单调' if ok else '—':6s} {r:8.2f}×")
        (mono if ok else other).append(k)
    print(f"\n满足 human>r101>n4 的指标：{mono or '无'}")
    print(f"其余 {len(other)} 项不满足")
    (ROOT / "results" / "aux_proxy_screen.json").write_text(
        json.dumps({"groups": per, "monotonic": mono}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/aux_proxy_screen.json（2 篇/组，仅作假设筛选）")


if __name__ == "__main__":
    main()
