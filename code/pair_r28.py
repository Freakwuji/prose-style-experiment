# -*- coding: utf-8 -*-
"""R6：生成器当自变量 —— 新臂（deepseek-flash / qwen-27b / glm）× 参照臂 r27·t，形态① 2AFC。

prompt 逐字相同（`results/prompts_r27/new_s1n4.txt`），只换生成器；
判者固定 `deepseek-flash`（R5 已用 ctrl 证明该档可读）。

用法：
    python code/pair_r28.py --build        # 造题包 + 摘录 + 验长度
    python code/pair_r28.py --run --key-file <key> [--tiers deepseek-flash]
    python code/pair_r28.py --score results/judge_r28.json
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

REF_DIR = ROOT / "results" / "samples_r27"          # s1t..s4t
NEW_DIR = ROOT / "results" / "samples_r28"          # s1d..s6d / q / g
EX = ROOT / "results" / "excerpts_r28"
SPEC = ROOT / "results" / "eval_specs" / "r28.json"
KEYS = ROOT / "results" / "eval_keys" / "r28.json"
OUT = ROOT / "results" / "judge_r28.json"
N = 480
NEW = {"r28·d": "d", "r28·q": "q", "r28·g": "g"}
REF = "r27·t"
Q = "这两段里，哪一段的文风更接近刘慈欣？只输出一个字母（A/B）："


def cut(t: str, n: int = N) -> str:
    """截恰好 n 个汉字；起点取 min(25%, 全长-n)，保证短样本也够 n 个。"""
    idx = [i for i, ch in enumerate(t) if "\u4e00" <= ch <= "\u9fff"]
    if len(idx) <= n:
        return t.strip()
    a = min(int(len(idx) * 0.25), len(idx) - n)
    b = a + n - 1
    return t[idx[a]:idx[b] + 1].strip()


def build() -> int:
    EX.mkdir(parents=True, exist_ok=True)
    refs = [REF_DIR / f"s{i}t.md" for i in range(1, 5)]
    refs = [p for p in refs if p.exists()]
    items, keys, gaps = [], {}, []
    for arm, tag in NEW.items():
        newf = [NEW_DIR / f"s{i}{tag}.md" for i in range(1, 7)]
        newf = [p for p in newf if p.exists()]
        if len(newf) < 6 or len(refs) < 4:
            raise SystemExit(f"!! {arm} 素材不足：新 {len(newf)} / 参照 {len(refs)}")
        for i in range(12):
            qid = f"{tag}{i+1:02d}"
            nf = newf[i % len(newf)]
            rf = refs[i % len(refs)]
            fn = EX / f"r28_{qid}_0.md"
            fr = EX / f"r28_{qid}_1.md"
            fn.write_text(cut(G.read_any(nf)), encoding="utf-8")
            fr.write_text(cut(G.read_any(rf)), encoding="utf-8")
            ln = len(G.CJK.findall(fn.read_text(encoding="utf-8")))
            lr = len(G.CJK.findall(fr.read_text(encoding="utf-8")))
            gaps.append((qid, ln, lr))
            items.append({"id": qid, "arm": arm,
                          "options": [{"arm": arm, "file": str(fn.relative_to(ROOT))},
                                      {"arm": REF, "file": str(fr.relative_to(ROOT))}]})
            keys[qid] = [arm, REF]
    bad = [g for g in gaps if abs(g[1] - g[2]) > 12]
    print(f"题 {len(items)}（3 新臂 × 12）；长度不合格 {len(bad)} 项")
    for g in bad[:6]:
        print(f"  {g[0]}: 新 {g[1]} vs 参照 {g[2]}")
    SPEC.write_text(json.dumps({
        "tag": "r28",
        "title": "R6 生成器自变量：新臂 vs r27·t（形态① 2AFC）",
        "question": Q, "n_options": 2,
        "caveats": ["两段都是生成文本，无真人", "prompt 逐字相同，只换生成器",
                    "参照臂 r27·t 只有 4 份素材、新臂 6 份，12 项里各轮转复用",
                    "判者 deepseek-flash（R5 的 ctrl 证明可读）"],
        "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    KEYS.write_text(json.dumps({"tag": "r28", "question": Q, "keys": keys,
                                "ref_arm": REF, "new_arms": list(NEW)},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ {SPEC.relative_to(ROOT)} / {KEYS.relative_to(ROOT)} / {len(list(EX.iterdir()))} 摘录")
    return 0 if not bad else 1


def run(tier: str, key: str, pace: float) -> int:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    doc = {"tag": "r28", "tier": tier, "question": Q, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") != "r28":
            raise SystemExit(f"!! {OUT.name} 不是本任务产物（tag={old.get('tag')!r}）")
        doc = old
        print(f"（续跑：已有 {len(doc['answers'])} 项）")
    for it in spec["items"]:
        if (doc["answers"].get(it["id"]) or {}).get("letter") in list("AB"):
            continue
        a = G.read_any(ROOT / it["options"][0]["file"])   # A = 新臂
        b = G.read_any(ROOT / it["options"][1]["file"])   # B = 参照
        flip = random.Random(zlib.crc32(it["id"].encode())).random() < 0.5
        A, B = (b, a) if flip else (a, b)
        raw = ask(tier, key, A, B, Q, pace)
        m = re.search(r"[AB]", raw.upper())
        let = m.group(0) if m else "?"
        # 未翻转时 A=新臂；翻转时 A=参照
        new_won = None if let == "?" else ((let == "B") if flip else (let == "A"))
        doc["answers"][it["id"]] = {"letter": let, "flipped": flip, "new_won": new_won}
        print(f"  {it['id']} ({it['arm']}) {let} → {'新臂' if new_won else ('参照' if new_won is False else '?')}")
        OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(pace)
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return score(OUT)


def score(path: Path) -> int:
    doc = json.loads(path.read_text(encoding="utf-8"))
    keys = json.loads(KEYS.read_text(encoding="utf-8"))["keys"]
    print(f"\n=== R6 生成器自变量（形态① 2AFC，判者 {doc['tier']}）===")
    print(f"{'新臂':<14}{'新臂被选':<20}{'位置':<28}{'二项 p':>9}  判定")
    per = {}
    for qid, v in doc["answers"].items():
        if v.get("new_won") is None:
            continue
        arm = keys[qid][0]
        per.setdefault(arm, []).append(bool(v["new_won"]))
    for arm, vals in per.items():
        n, k = len(vals), sum(vals)
        lo, hi = wilson(k, n)
        p = binom_two(k, n)
        if k / n > .5 and p < .05:
            j = "**有改善**"
        elif k / n < .5 and p < .05:
            j = "反向（参照更好）"
        else:
            j = "无可检出差异"
        print(f"{arm:<14}{f'{k}/{n} = {k/n:.1%}':<20}{f'[{lo:.1%}, {hi:.1%}]':<28}{p:>9.4f}  {j}")
    print("\n判定线（预注册 plans/26）：≥10/12 且 p<0.05 才算有改善；8–9/12 一律记「无差异」。")
    print("⚠ 参照臂 4 份、新臂 6 份素材、各轮转复用 ⇒ 有效独立对数 ≈4–6，p 值偏乐观。")
    print("⚠ 若某臂「有改善」，按预注册须在 qwen-flash 上复跑同一批 12 项；未复现则只记「单档位一次阳性」。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--tiers", default="deepseek-flash")
    ap.add_argument("--key-file", default="")
    ap.add_argument("--pace", type=float, default=2.0)
    ap.add_argument("--score", default="")
    a = ap.parse_args()
    if a.build:
        return build()
    if a.score:
        return score(Path(a.score))
    if a.run:
        return run(a.tiers, (lambda p: next(l.strip() for l in p.read_text(
            encoding="utf-8-sig").splitlines() if l.strip() and not l.startswith("#")))(
            Path(a.key_file)), a.pace)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
