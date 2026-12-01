# -*- coding: utf-8 -*-
"""三选一包 v3：硬过滤排版伪影后用**表面距离**择优，并接受「不保证每臂都有」。

R11 教训（`plans/18` §1.2）：包里有 21 处不对称，24/24 全中不能归因于文风。
v3 的规则（比 v2 更硬）：
1. **硬过滤**（不过滤就不进池）：
   · 引号字形必须与原件的**字形类别一致**（`“”` / `「」` 分属两类；直引号 `"` 一律排除——
     这是外部实测里把对话率算成 0% 的那种伪影，`11` §一.2）；
   · 不含半角阿拉伯数字；
   · 段数 ≤ 20 且段均长 ≥ 40（排除 s1k_r1 那种 55 段的离群样本）。
2. **软打分**（距离越小越可能被选中）：段均长、逗号/句、破折/省略的有无。
3. 机器候选 = 新臂 1 份 + 旧臂 1 份；若该场景没有合规旧臂样本，则用新臂第 2 份并在键里标 `same_arm`。
4. 控制题三份全机器，同样硬过滤，用于估计「没有原件时判者会不会照样高一致地挑一份」。

用法：python code/make_triplet2.py r12 K
产出：evals/blind/<tag>/q01..q06.txt；键 → results/blind_keys/<tag>.json
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from make_r6_batch import SRC_DIR, clean                              # noqa: E402
from metrics import n_chars, paragraphs, sentences                   # noqa: E402

RES = ROOT / "results"
SEED = 20261213
LAB = ["甲", "乙", "丙"]
HALF_DIGIT = re.compile(r"[0-9]")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def glyph(t: str) -> str:
    if '"' in t:
        return "直"
    if "“" in t:
        return "“”"
    if "「" in t:
        return "「」"
    return "无"


def prof(t: str) -> dict:
    ps = paragraphs(t)
    lens = [n_chars(p) for p in ps] or [0]
    ss = [s for s in sentences(t) if n_chars(s) > 0] or [""]
    return {"段数": len(ps), "段均长": sum(lens) / len(lens),
            "逗号/句": sum(s.count("，") for s in ss) / len(ss),
            "引号": glyph(t), "省略": ("……" in t or "..." in t), "破折": "——" in t,
            "字数": n_chars(t)}


def dist(a: dict, b: dict) -> float:
    return (abs(a["段均长"] - b["段均长"]) / 100.0
            + abs(a["逗号/句"] - b["逗号/句"])
            + 0.4 * (a["省略"] != b["省略"])
            + 0.4 * (a["破折"] != b["破折"]))


def ok(t: str, ref: dict) -> bool:
    p = prof(t)
    return (p["引号"] == ref["引号"] and p["引号"] != "直" and not HALF_DIGIT.search(t)
            and p["段数"] <= 20 and p["段均长"] >= 40 and p["字数"] > 400)


def load(batch: str, arm: str) -> list[tuple[str, str]]:
    d = RES / f"samples_{batch}"
    fs = sorted(d.glob(f"*{arm.lower()}_r*.md")) or sorted(d.glob(f"*{arm.lower()}.md"))
    return [(f.stem, f.read_text(encoding="utf-8", errors="replace")) for f in fs]


INSTR = """下面是三段同一场景的中文小说片段，分别标记为【甲】【乙】【丙】。
其中有一段是**已出版小说里的原文**，另外两段是照它的风格仿写的。

请判断：哪一段最像是那份已出版的原作？

判定纪律（只比文体，不比内容是否合理）：
· 比句法：分句长短、逗号密度、句子长短的变化；
· 比段落：每段多长、段落之间的长短差异；
· 比语言习惯：虚词与方位词、动作词的用法，修辞的克制程度；
· 比标点：引号与破折号、省略号怎么用；
· 不要因为错字、断行、个别标点异常就判断它不像原文——原文来自扫描件，本身有错字。
· 不要以「我认出这是哪篇作品」为依据；也不要因为某一份明显更差/更好就反推。

只回答一个标签：甲、乙、丙。
"""


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "r12"
    new_arm = sys.argv[2] if len(sys.argv) > 2 else "K"
    rng = random.Random(SEED)

    new: dict[str, list] = {}
    for x, t in load("r12", new_arm):
        new.setdefault(x[:2], []).append((x, t))
    old: list[tuple[str, str]] = []
    for b in ("r7", "r8", "r9", "r10"):
        for a in ("E", "F", "G", "H"):
            old += [(f"{x}@{b}", t) for x, t in load(b, a)]
    old_for_ctrl = list(old)
    if len(sys.argv) > 3 and sys.argv[3] == "kk":
        # 只比「原件 vs 同臂两份」：把跨臂的表面差异（H 的段均长 171、破折号）彻底排除，
        # 这样命中率就只反映「K 与真人是否还分得开」，是该臂最干净的检验。
        # 控制题仍用全机池（控制题本来就没有原件，跨臂不影响它）。
        old = []

    BL = ROOT / "evals" / "blind" / tag
    BL.mkdir(parents=True, exist_ok=True)
    for p in BL.glob("q0*.txt"):
        p.unlink()

    key, dropped = {}, []
    for i, sid in enumerate(("s1", "s2", "s3", "s4"), 1):
        orig = clean((SRC_DIR / f"{sid}.txt").read_text(encoding="utf-8", errors="replace"))
        po = prof(orig)
        kpool = [p for p in new.get(sid, []) if ok(p[1], po)]
        opool = [(x, t) for x, t in old if sid in x and ok(t, po)]
        if not kpool:
            print(f"!! {sid} 无合规新臂样本"); return 1
        best_new = min(kpool, key=lambda z: dist(po, prof(z[1])))
        best_old = min(opool, key=lambda z: dist(po, prof(z[1]))) if opool else None
        same_arm = best_old is None
        if same_arm:
            rest = [p for p in kpool if p[0] != best_new[0]]
            if not rest:
                print(f"!! {sid} 旧臂与同臂备选都为空"); return 1
            best_old = min(rest, key=lambda z: dist(po, prof(z[1])))
            dropped.append(sid)
        cands = [("原件", orig), (f"{new_arm}:{best_new[0]}", best_new[1]),
                 (("同臂:" if same_arm else "") + str(best_old[0]), best_old[1])]
        rng.shuffle(cands)
        lab = {LAB[j]: c[0] for j, c in enumerate(cands)}
        qid = f"q{i:02d}"
        (BL / f"{qid}.txt").write_text(
            INSTR + "\n" + "\n\n".join(f"【{LAB[j]}】\n{c[1]}" for j, c in enumerate(cands)),
            encoding="utf-8")
        key[qid] = {"scene": sid, "labels": lab, "control": False, "same_arm": same_arm,
                    "original_label": [k for k, v in lab.items() if v == "原件"][0],
                    "profiles": {LAB[j]: {k: (round(v, 2) if isinstance(v, float) else v)
                                          for k, v in prof(c[1]).items()} for j, c in enumerate(cands)}}
        print(f"  {qid} {sid} 原件在 {key[qid]['original_label']}｜{lab}")

    for j, sid in enumerate(("s1", "s4"), 5):
        orig = clean((SRC_DIR / f"{sid}.txt").read_text(encoding="utf-8", errors="replace"))
        po = prof(orig)
        pool = [p for p in new.get(sid, []) if ok(p[1], po)]
        pool += [(x, t) for x, t in old_for_ctrl if sid in x and ok(t, po)]
        if len(pool) < 3:
            print(f"!! 控制 {sid} 只有 {len(pool)} 份合规"); return 1
        # 取表面距离最接近原件的三份（都用它们的「接近原件」难度）
        pool = sorted(pool, key=lambda z: dist(po, prof(z[1])))[:3]
        cands = [(str(x), t) for x, t in pool]
        rng.shuffle(cands)
        lab = {LAB[k]: c[0] for k, c in enumerate(cands)}
        qid = f"q{j:02d}"
        (BL / f"{qid}.txt").write_text(
            INSTR + "\n" + "\n\n".join(f"【{LAB[k]}】\n{c[1]}" for k, c in enumerate(cands)),
            encoding="utf-8")
        key[qid] = {"scene": sid, "labels": lab, "control": True, "same_arm": False,
                    "original_label": None,
                    "profiles": {LAB[k]: {a: (round(b, 2) if isinstance(b, float) else b)
                                          for a, b in prof(c[1]).items()} for k, c in enumerate(cands)}}
        print(f"  {qid} {sid} [控制(全机)] {lab}")

    kp = RES / "blind_keys"
    kp.mkdir(parents=True, exist_ok=True)
    (kp / f"{tag}.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{len(key)} 题 → {BL}\n键 → {kp / (tag + '.json')}")
    if dropped:
        print(f"注意：{dropped} 无合规旧臂样本，第二份机器文本取自同一臂（键里 same_arm=true）")
    print(f"下一步：python code/check_packet_symmetry.py {tag}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
