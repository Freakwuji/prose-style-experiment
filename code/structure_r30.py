# -*- coding: utf-8 -*-
"""R7-2b：结构受控的「真假对照」——判者认出真人，是不是靠段落结构？

只改**换行位置**，一个字都不动：
  B1 fine   ：两段都改成「一句一段」（段数对齐到 ~25）
  B2 coarse ：两段都按字数额度合并成**恰好 4 段**（段数对齐到 4）
基线即 R5 的 ctrl（真 10/12 @ deepseek-flash、12/12 @ qwen-flash），自然结构下 真≈4.3 段、t≈25 段。

用法：
    python code/structure_r30.py --build
    python code/structure_r30.py --run --key-file <key> [--tier deepseek-flash]
    python code/structure_r30.py --score results/judge_r30.json
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from pair_r27b import ask, binom_two, wilson  # noqa: E402

SRC = ROOT / "results" / "excerpts_r27b"     # r27b_qNN_0.md = 真, _3.md = 参照臂 r27·t
EX = ROOT / "results" / "excerpts_r30"
SPEC = ROOT / "results" / "eval_specs" / "r30.json"
KEYS = ROOT / "results" / "eval_keys" / "r30.json"
OUT = ROOT / "results" / "judge_r30.json"
Q = "这两段里，哪一段更接近刘慈欣的文风？只输出一个字母（A/B）："
CONDS = {"B1": "fine", "B2": "coarse"}


def sents(t: str) -> list[str]:
    # 句内空白全部挤掉——否则源文本里的换行会残留在"句子"里，使段数统计与重排失真
    out = [re.sub(r"\s+", "", s) for s in G.SENT.split(t)]
    return [s for s in out if s] or [re.sub(r"\s+", "", t)]


def reflow(t: str, mode: str) -> str:
    ss = sents(t)
    if mode == "fine":                      # 一句一段
        return "\n\n".join(ss)
    # coarse：按累计字数额度在**句子边界**并成恰好 4 段（句子完整、顺序不变、不改字）
    n = 4
    c = [len(G.CJK.findall(s)) for s in ss]
    total = sum(c)
    quota = total / n
    groups, cur, acc = [], [], 0
    for s, cn in zip(ss, c):
        cur.append(s)
        acc += cn
        if len(groups) < n - 1 and acc >= quota:
            groups.append("".join(cur))
            cur, acc = [], 0
    if cur:
        groups.append("".join(cur))
    while len(groups) > n:                  # 句子过短时可能多出，合并最短的相邻两段
        i = min(range(len(groups) - 1), key=lambda j: len(groups[j]) + len(groups[j + 1]))
        groups[i:i + 2] = [groups[i] + groups[i + 1]]
    return "\n\n".join(groups)


def build() -> int:
    EX.mkdir(parents=True, exist_ok=True)
    items, keys = [], {}
    for qn in range(1, 13):
        qid = f"q{qn:02d}"
        real = (SRC / f"r27b_{qid}_0.md").read_text(encoding="utf-8")
        fake = (SRC / f"r27b_{qid}_3.md").read_text(encoding="utf-8")
        for cond, mode in CONDS.items():
            for tag, txt in (("0", real), ("1", fake)):
                p = EX / f"r30_{cond}_{qid}_{tag}.md"
                p.write_text(reflow(txt, mode), encoding="utf-8")
        for cond in CONDS:
            k = f"{cond}|{qid}"
            items.append({"id": k, "cond": cond,
                          "options": [{"arm": "刘慈欣", "file": f"results/excerpts_r30/r30_{cond}_{qid}_0.md"},
                                      {"arm": "r27·t", "file": f"results/excerpts_r30/r30_{cond}_{qid}_1.md"}]})
            keys[k] = ["刘慈欣", "r27·t"]
    # 验：段数是否真被对齐、字数是否未变
    bad = []
    for it in items:
        ps = []
        for o in it["options"]:
            t = (ROOT / o["file"]).read_text(encoding="utf-8")
            ps.append((len([x for x in t.split("\n") if x.strip()]),
                       len(G.CJK.findall(t))))
        want = 4 if it["cond"] == "B2" else None
        if want and any(p[0] != want for p in ps):
            bad.append((it["id"], "段数未达 4", ps))
        if any(abs(p[1] - ps[0][1]) > 15 for p in ps):
            bad.append((it["id"], "字数不齐", ps))
    SPEC.write_text(json.dumps({"tag": "r30",
                                "title": "R7-2b 结构受控真假对照（只改换行，不改字）",
                                "question": Q, "n_options": 2,
                                "caveats": ["B1=两边一句一段；B2=两边恰好 4 段",
                                            "基线（自然结构）见 results/pair_r27b.json 的 ctrl 条件",
                                            "只改换行位置，未改一个字"],
                                "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    KEYS.write_text(json.dumps({"tag": "r30", "question": Q, "keys": keys},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"题 {len(items)}（{len(CONDS)} 条件 × 12）；结构/长度不合格 {len(bad)} 项")
    for b in bad[:6]:
        print("  ", b)
    return 0 if not bad else 1


def run(tier: str, key: str, pace: float) -> int:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    doc = {"tag": "r30", "tier": tier, "question": Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") != "r30":
            raise SystemExit(f"!! {OUT.name} 不是本任务产物")
        doc = old
    for it in spec["items"]:
        if (doc["answers"].get(it["id"]) or {}).get("letter") in list("AB"):
            continue
        a = (ROOT / it["options"][0]["file"]).read_text(encoding="utf-8")   # A=真
        b = (ROOT / it["options"][1]["file"]).read_text(encoding="utf-8")   # B=t
        flip = random.Random(zlib.crc32(it["id"].encode())).random() < 0.5
        A, B = (b, a) if flip else (a, b)
        raw = ask(tier, key, A, B, Q, pace)
        m = re.search(r"[AB]", raw.upper())
        let = m.group(0) if m else "?"
        real_won = None if let == "?" else ((let == "B") if flip else (let == "A"))
        doc["answers"][it["id"]] = {"letter": let, "flipped": flip, "real_won": real_won}
        print(f"  {it['id']} {let} → {'真' if real_won else ('t' if real_won is False else '?')}")
        OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(pace)
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return score(OUT)


def score(path: Path) -> int:
    doc = json.loads(path.read_text(encoding="utf-8"))
    print(f"\n=== R7-2b 结构受控真假对照（判者 {doc['tier']}）===")
    print("基线（自然结构，R5 ctrl）：真 10/12 = 83.3%，p=0.039（deepseek-flash）；12/12（qwen-flash）")
    print(f"\n{'条件':<6}{'真品被选':<20}{'Wilson':<24}{'二项 p':>9}  读法")
    per = {}
    for k, v in doc["answers"].items():
        if v.get("real_won") is None:
            continue
        per.setdefault(k.split("|")[0], []).append(bool(v["real_won"]))
    for cond, vals in sorted(per.items()):
        n, k = len(vals), sum(vals)
        lo, hi = wilson(k, n)
        p = binom_two(k, n)
        if k >= 10 and p < .05:
            j = "结构不是载体（判者仍认得出真人）"
        elif k <= 7 and p > .05:
            j = "**结构是载体**（对齐段落后判者认不出真人了）"
        else:
            j = "部分（8–9/12，不下结论）"
        print(f"{cond:<6}{f'{k}/{n} = {k/n:.1%}':<20}{f'[{lo:.1%}, {hi:.1%}]':<24}{p:>9.4f}  {j}")
    print("\n判据（预注册 plans/28 §6b）：≥10/12 且 p<0.05 ⇒ 结构不是载体；≤7/12 且 p>0.05 ⇒ 结构是载体。")
    print("⚠ 每条件 12 项来自 12 道题的真/伪各 1 段，但 t 侧只有 4 份独立素材（各复用 3 次）。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--tier", default="deepseek-flash")
    ap.add_argument("--key-file", default="")
    ap.add_argument("--pace", type=float, default=2.0)
    ap.add_argument("--score", default="")
    a = ap.parse_args()
    if a.build:
        return build()
    if a.score:
        return score(Path(a.score))
    if a.run:
        k = next(l.strip() for l in Path(a.key_file).read_text(encoding="utf-8-sig").splitlines()
                 if l.strip() and not l.startswith("#"))
        return run(a.tier, k, a.pace)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
