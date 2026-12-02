# -*- coding: utf-8 -*-
"""R10：标点停顿操纵实验（零生成，24 次判者调用）。

把 r27·t 摘录里均匀间隔的若干**句号**改成**逗号**（一个字都不动），
使「逗号/句号」从 ≈0.55 升到 ≈3.0（对齐真人中位），然后：
  A：真人① vs t-punct  → 识别力是否下降
  B：t 原版 vs t-punct  → 判者能否察觉这次改动

用法：
    python code/punct_r33.py --build
    python code/punct_r33.py --run --key-file <key>
    python code/punct_r33.py --score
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

SRC = ROOT / "results" / "excerpts_r27b"
EX = ROOT / "results" / "excerpts_r33"
SPEC = ROOT / "results" / "eval_specs" / "r33.json"
KEYS = ROOT / "results" / "eval_keys" / "r33.json"
OUT = ROOT / "results" / "judge_r33.json"
Q = "这两段里，哪一段更接近刘慈欣的文风？只输出一个字母（A/B）："
TARGET = 3.0


def punct_fix(t: str) -> tuple[str, dict]:
    P = t.count("。")
    C = t.count("，")
    if P < 2:
        return t, {"k": 0, "before": (C, P), "after": (C, P)}
    k = int(round((TARGET * P - C) / (1 + TARGET)))
    k = max(0, min(k, P - 1))
    pos = [i for i, ch in enumerate(t) if ch == "。"]
    # 均匀挑 k 个（跳过最后一个句号）
    cand = pos[:-1] if len(pos) > 1 else pos
    if k > 0 and cand:
        step = max(1, len(cand) // k)
        pick = set(cand[::step][:k])
    else:
        pick = set()
    out = "".join("，" if i in pick else ch for i, ch in enumerate(t))
    return out, {"k": len(pick), "before": (C, P),
                 "after": (out.count("，"), out.count("。"))}


def build() -> int:
    EX.mkdir(parents=True, exist_ok=True)
    items, keys, log = [], {}, []
    for qn in range(1, 13):
        qid = f"q{qn:02d}"
        real = (SRC / f"r27b_{qid}_0.md").read_text(encoding="utf-8")
        fake = (SRC / f"r27b_{qid}_3.md").read_text(encoding="utf-8")
        fp, info = punct_fix(fake)
        log.append((qid, info))
        # A：真人 vs t-punct
        (EX / f"A_{qid}_0.md").write_text(real, encoding="utf-8")
        (EX / f"A_{qid}_1.md").write_text(fp, encoding="utf-8")
        # B：t 原版 vs t-punct
        (EX / f"B_{qid}_0.md").write_text(fake, encoding="utf-8")
        (EX / f"B_{qid}_1.md").write_text(fp, encoding="utf-8")
        items.append({"id": f"A|{qid}", "cond": "A",
                      "options": [{"arm": "刘慈欣", "file": f"results/excerpts_r33/A_{qid}_0.md"},
                                  {"arm": "r27·t-punct", "file": f"results/excerpts_r33/A_{qid}_1.md"}]})
        items.append({"id": f"B|{qid}", "cond": "B",
                      "options": [{"arm": "r27·t", "file": f"results/excerpts_r33/B_{qid}_0.md"},
                                  {"arm": "r27·t-punct", "file": f"results/excerpts_r33/B_{qid}_1.md"}]})
        keys[f"A|{qid}"] = ["刘慈欣", "r27·t-punct"]
        keys[f"B|{qid}"] = ["r27·t", "r27·t-punct"]
    SPEC.write_text(json.dumps({"tag": "r33",
                                "title": "R10 标点停顿操纵：句号→逗号，使逗号/句号对齐真人",
                                "question": Q, "n_options": 2,
                                "caveats": ["只改标点，未改一个字",
                                            "A=真人 vs t-punct（识别力）；B=t vs t-punct（可察觉性）",
                                            "基线 A 对应 R5 ctrl：真① vs t 原版 = 10/12"],
                                "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    KEYS.write_text(json.dumps({"tag": "r33", "question": Q, "keys": keys},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    (EX / "transform_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    print(f"题 {len(items)}（A 12 + B 12）；变换明细：")
    for qid, info in log[:6]:
        b, a = info["before"], info["after"]
        print(f"  {qid}: 句号→逗号 {info['k']} 处；逗号/句号 {b[0]}/{b[1]}={b[0]/max(b[1],1):.2f}"
              f" → {a[0]}/{a[1]}={a[0]/max(a[1],1):.2f}")
    txt = [json.loads(x) for x in []]  # noqa: F841
    import statistics
    rs = [(i["after"][0] / max(i["after"][1], 1)) for _, i in log]
    print(f"  变换后 逗号/句号 中位 {statistics.median(rs):.2f}（目标 {TARGET}）")
    print(f"→ {SPEC.relative_to(ROOT)} / {KEYS.relative_to(ROOT)}")
    return 0


def run(tier: str, key: str, pace: float) -> int:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    doc = {"tag": "r33", "tier": tier, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") != "r33":
            raise SystemExit(f"!! {OUT.name} 不是本任务产物")
        doc = old
    for it in spec["items"]:
        if (doc["answers"].get(it["id"]) or {}).get("letter") in list("AB"):
            continue
        a = (ROOT / it["options"][0]["file"]).read_text(encoding="utf-8")   # A=第一项
        b = (ROOT / it["options"][1]["file"]).read_text(encoding="utf-8")   # B=第二项
        flip = random.Random(zlib.crc32(it["id"].encode())).random() < 0.5
        A, B = (b, a) if flip else (a, b)
        raw = ask(tier, key, A, B, Q, pace)
        m = re.search(r"[AB]", raw.upper())
        let = m.group(0) if m else "?"
        cond = it["cond"]
        # 未翻转：A=第一项（A条件=真人；B条件=t 原版）
        first = None if let == "?" else ((let == "A") if not flip else (let == "B"))
        doc["answers"][it["id"]] = {"letter": let, "flipped": flip, "first_chosen": first}
        if cond == "A":
            print(f"  {it['id']} {let} → {'真' if first else ('t-punct' if first is False else '?')}")
        else:
            print(f"  {it['id']} {let} → {'t 原版' if first else ('t-punct' if first is False else '?')}")
        OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(pace)
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return score()


def score() -> int:
    doc = json.loads(OUT.read_text(encoding="utf-8"))
    print(f"\n=== R10 标点操纵（判者 {doc['tier']}）===")
    for cond, label, base in (("A", "真人被选（vs t-punct）", "基线 10/12 = 83.3%"),
                              ("B", "t 原版被选（vs t-punct）", "随机 = 50%")):
        vals = [bool(v["first_chosen"]) for k, v in doc["answers"].items()
                if k.startswith(cond + "|") and v.get("first_chosen") is not None]
        n, k = len(vals), sum(vals)
        lo, hi = wilson(k, n)
        p = binom_two(k, n)
        print(f"{cond} {label}: {k}/{n} = {k/n:.1%} [{lo:.1%}, {hi:.1%}]  p={p:.4f}   （{base}）")
    print("\n判据（预注册 plans/34 §3）：")
    print("  A ≥10/12 且 p<.05 ⇒ 标点族不是识别主因；A 掉到 ≤7/12 ⇒ 标点族是主因之一。")
    print("  B ≥10/12 ⇒ 标点差异可被察觉；B ≈50% ⇒ 判者不看标点这一层。")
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
