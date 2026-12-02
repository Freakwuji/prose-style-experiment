# -*- coding: utf-8 -*-
"""R8：B2（段数对齐）功效扩展 —— 同一批 24 题，nat vs B2 配对 McNemar。

n01–n12 用真人①（`excerpts_r27b/*_0`），nat/B2 都已有（R5 ctrl / R7）。
m01–m12 用**真人②**（`excerpts_r27b/*_1`，此前从未判过），本轮新判 nat + B2 各 12 项。

用法：
    python code/b2_power_r31.py --build
    python code/b2_power_r31.py --run --key-file <key> [--tier deepseek-flash]
    python code/b2_power_r31.py --score
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import zlib
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import gate_axes as G  # noqa: E402
from pair_r27b import ask, wilson  # noqa: E402
from structure_r30 import reflow  # noqa: E402

SRC = ROOT / "results" / "excerpts_r27b"
EX = ROOT / "results" / "excerpts_r31"
SPEC = ROOT / "results" / "eval_specs" / "r31.json"
KEYS = ROOT / "results" / "eval_keys" / "r31.json"
OUT = ROOT / "results" / "judge_r31.json"
OLD_R7 = ROOT / "results" / "judge_r30.json"          # B2 on n01..n12
OLD_R5 = ROOT / "results" / "pair_r27b.json"          # nat(ctrl) on n01..n12
Q = "这两段里，哪一段更接近刘慈欣的文风？只输出一个字母（A/B）："
REAL = {"n": "0", "m": "1"}                            # 真人① / 真人②
CONDS = ("nat", "B2")


def build() -> int:
    EX.mkdir(parents=True, exist_ok=True)
    items, keys = [], {}
    for pre, idx in REAL.items():
        for qn in range(1, 13):
            qid = f"{pre}{qn:02d}"
            real = (SRC / f"r27b_q{qn:02d}_{idx}.md").read_text(encoding="utf-8")
            fake = (SRC / f"r27b_q{qn:02d}_3.md").read_text(encoding="utf-8")
            for cond in CONDS:
                rt = real if cond == "nat" else reflow(real, "coarse")
                ft = fake if cond == "nat" else reflow(fake, "coarse")
                pa = EX / f"r31_{cond}_{qid}_0.md"
                pb = EX / f"r31_{cond}_{qid}_1.md"
                pa.write_text(rt, encoding="utf-8")
                pb.write_text(ft, encoding="utf-8")
                k = f"{cond}|{qid}"
                items.append({"id": k, "cond": cond, "real_set": pre,
                              "options": [{"arm": "刘慈欣",
                                           "file": f"results/excerpts_r31/r31_{cond}_{qid}_0.md"},
                                          {"arm": "r27·t",
                                           "file": f"results/excerpts_r31/r31_{cond}_{qid}_1.md"}]})
                keys[k] = ["刘慈欣", "r27·t"]
    SPEC.write_text(json.dumps({"tag": "r31",
                                "title": "R8 B2 功效扩展：nat vs B2，同题配对（真人①+真人②）",
                                "question": Q, "n_options": 2,
                                "caveats": ["nat=自然结构；B2=两边都压成恰好 4 段",
                                            "n01-n12 真人①，m01-m12 真人②（r27b 的 _1，此前未判）",
                                            "只改换行位置，未改一个字"],
                                "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    KEYS.write_text(json.dumps({"tag": "r31", "question": Q, "keys": keys},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    # 局部核验：字数与段数
    print(f"题 {len(items)}（24 题 × 2 条件）")
    for cond in CONDS:
        seg = [it for it in items if it["cond"] == cond]
        ds, ls = [], []
        for it in seg:
            for o in it["options"]:
                t = (ROOT / o["file"]).read_text(encoding="utf-8")
                ds.append(len([x for x in t.split("\n") if x.strip()]))
                ls.append(len(G.CJK.findall(t)))
        print(f"  {cond}: 段数 中位{sorted(ds)[len(ds)//2]} 范围[{min(ds)},{max(ds)}]；"
              f"字数 范围[{min(ls)},{max(ls)}]")
    print(f"→ {SPEC.relative_to(ROOT)} / {KEYS.relative_to(ROOT)} / {len(list(EX.iterdir()))} 摘录")
    return 0


def run(tier: str, key: str, pace: float) -> int:
    """只跑 m01–m12（n01–n12 已有历史读数）。"""
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    doc = {"tag": "r31", "tier": tier, "question": Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") != "r31":
            raise SystemExit(f"!! {OUT.name} 不是本任务产物")
        doc = old
    todo = [it for it in spec["items"] if it["real_set"] == "m"]
    for it in todo:
        if (doc["answers"].get(it["id"]) or {}).get("letter") in list("AB"):
            continue
        a = (ROOT / it["options"][0]["file"]).read_text(encoding="utf-8")
        b = (ROOT / it["options"][1]["file"]).read_text(encoding="utf-8")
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
    return score()


def mcnemar(b: int, c: int) -> float:
    """精确 McNemar：不一致对 b/c 的二项双侧检验。"""
    n = b + c
    if n == 0:
        return 1.0
    pmf = [comb(n, i) * .5 ** n for i in range(n + 1)]
    k = min(b, c)
    return min(1.0, 2 * sum(pmf[:k + 1]))


def load_all() -> dict[tuple[str, str], bool]:
    """返回 {(cond, qid): 真人是否被选}，把 R5/R7/R8 三个来源合到一起。"""
    out: dict[tuple[str, str], bool] = {}
    r7 = json.loads(OLD_R7.read_text(encoding="utf-8"))["answers"]
    for k, v in r7.items():
        cond, qid = k.split("|")
        if v.get("real_won") is not None:
            out[("B2", f"n{qid[1:]}")] = bool(v["real_won"])
    r5 = json.loads(OLD_R5.read_text(encoding="utf-8"))["runs"]["deepseek-flash"]["answers"]
    for k, v in r5.items():
        kind, qid = k.split("|")
        if kind == "ctrl" and v.get("letter") in list("AB"):
            first = v["picked"] == "第一段"
            out[("nat", f"n{qid[1:]}")] = bool(first)
    if OUT.exists():
        r8 = json.loads(OUT.read_text(encoding="utf-8"))["answers"]
        for k, v in r8.items():
            cond, qid = k.split("|")
            if v.get("real_won") is not None:
                out[(cond, qid)] = bool(v["real_won"])
    return out


def score() -> int:
    d = load_all()
    print("\n=== R8：结构对齐（B2）是否削弱识别力 —— 同题配对 McNemar ===")
    print(f"{'条件':<6}{'n':>3}{'真人被选':>10}{'比例':>9}{'Wilson':>20}")
    for cond in CONDS:
        vals = [v for (c, _), v in d.items() if c == cond]
        n, k = len(vals), sum(vals)
        lo, hi = wilson(k, n)
        print(f"{cond:<6}{n:>3}{k:>10}{k/n:>9.1%}   [{lo:.1%}, {hi:.1%}]")
    both = [(q, d[("nat", q)], d[("B2", q)]) for q in {q for (_, q) in d}
            if ("nat", q) in d and ("B2", q) in d]
    b = sum(1 for _, a, c in both if a and not c)      # nat 中、B2 不中
    c_ = sum(1 for _, a, c in both if c and not a)
    p = mcnemar(b, c_)
    print(f"\n配对 n={len(both)}：nat 中&B2 不中 = {b}；B2 中&nat 不中 = {c_}；一致 = {len(both)-b-c_}")
    print(f"精确 McNemar 双侧 p = {p:.4f}")
    if p < .05 and b > c_:
        print("判定：**结构对齐削弱识别力 ⇒ 段落结构是部分载体**")
    elif p < .05 and c_ > b:
        print("判定：**B2 反而更强（反直觉）**，原样上报")
    else:
        print("判定：**结构对齐不削弱识别力 ⇒ 段落结构不是载体**（R7 的「部分」降级为无效应）")
    print("\n⚠ 每道题的真人与假文本各只有 1 段；t 侧仍是 4 份素材轮转，有效独立对数 <24。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--tier", default="deepseek-flash")
    ap.add_argument("--key-file", default="")
    ap.add_argument("--pace", type=float, default=2.0)
    ap.add_argument("--score", action="store_true")
    a = ap.parse_args()
    if a.build:
        return build()
    if a.run:
        k = next(l.strip() for l in Path(a.key_file).read_text(encoding="utf-8-sig").splitlines()
                 if l.strip() and not l.startswith("#"))
        return run(a.tier, k, a.pace)
    if a.score:
        return score()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
