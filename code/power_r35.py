# -*- coding: utf-8 -*-
"""R12：形态① 的分辨力正对照 —— 伪作 vs 伪作（零生成）。

P1 大对比：r28·d（deepseek-flash）vs r28·q（qwen-27b）
P2 中等：  r27·t（qwen-flash）vs r28·q（qwen-27b）
问句与形态① 完全一致。每条件 12 项，判者 deepseek-flash。

用法：
    python code/power_r35.py --run --key-file <key>
    python code/power_r35.py --score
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
from pair_r27b import ask, binom_two, wilson  # noqa: E402

EX28 = ROOT / "results" / "excerpts_r28"
EX27 = ROOT / "results" / "excerpts_r27b"
OUT = ROOT / "results" / "judge_r35.json"
Q = "这两段里，哪一段更接近刘慈欣的文风？只输出一个字母（A/B）："


def files(cond: str) -> tuple[list[Path], list[Path]]:
    d = [EX28 / f"r28_d{i:02d}_0.md" for i in range(1, 7)]
    q = [EX28 / f"r28_q{i:02d}_0.md" for i in range(1, 7)]
    t = [EX27 / f"r27b_q{i:02d}_3.md" for i in range(1, 13)]
    d = [p for p in d if p.exists()]
    q = [p for p in q if p.exists()]
    t = [p for p in t if p.exists()]
    if cond == "P1":
        return d, q
    return t, q


def run(tier: str, key: str, pace: float) -> int:
    doc = {"tag": "r35", "tier": tier, "question": Q, "answers": {},
           "note": "形态① 分辨力正对照：P1 大对比(d vs q)、P2 中等(t vs q)。无 ground truth，只看是否显著偏离 50%。"}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") != "r35":
            raise SystemExit(f"!! {OUT.name} 不是本任务产物")
        doc = old
    for cond in ("P1", "P2"):
        left, right = files(cond)
        if not left or not right:
            print(f"  !! {cond} 素材缺失，跳过")
            continue
        for i in range(12):
            k = f"{cond}|{i+1:02d}"
            if (doc["answers"].get(k) or {}).get("letter") in list("AB"):
                continue
            lp = left[i % len(left)]
            rp = right[i % len(right)]
            a = lp.read_text(encoding="utf-8")      # 第一项 = left 臂
            b = rp.read_text(encoding="utf-8")      # 第二项 = right 臂
            flip = random.Random(zlib.crc32(k.encode())).random() < 0.5
            A, B = (b, a) if flip else (a, b)
            raw = ask(tier, key, A, B, Q, pace)
            m = re.search(r"[AB]", raw.upper())
            let = m.group(0) if m else "?"
            left_picked = None if let == "?" else ((let == "B") if flip else (let == "A"))
            doc["answers"][k] = {"letter": let, "flipped": flip, "left_picked": left_picked,
                                 "left": lp.name, "right": rp.name, "cond": cond}
            print(f"  {k} {let} → {'left' if left_picked else ('right' if left_picked is False else '?')}"
                  f"  ({lp.name} vs {rp.name})")
            OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(pace)
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return score()


def score() -> int:
    doc = json.loads(OUT.read_text(encoding="utf-8"))
    name = {"P1": "P1 大对比（d vs q，不同模型族）", "P2": "P2 中等（t vs q，同族不同规模）"}
    print(f"\n=== R12 形态① 分辨力正对照（判者 {doc['tier']}）===")
    print("无 ground truth：只看判者是否**显著偏离 50%**（偏离即证明有分辨力，偏向谁不必解释）\n")
    print(f"{'条件':<34}{'一侧被选':<20}{'Wilson':<24}{'二项 p':>9}  判定")
    res = {}
    for cond in ("P1", "P2"):
        vals = [bool(v["left_picked"]) for k, v in doc["answers"].items()
                if v.get("cond") == cond and v.get("left_picked") is not None]
        n, k = len(vals), sum(vals)
        if n == 0:
            continue
        lo, hi = wilson(k, n)
        p = binom_two(k, n)
        if p < .05:
            j = "**有分辨力**"
        elif 5 <= k <= 7:
            j = "**无分辨力（≈随机）**"
        else:
            j = "边缘（8/12 或 4/12），记部分"
        res[cond] = (k, n, p, j)
        print(f"{name[cond]:<34}{f'{k}/{n} = {k/n:.1%}':<20}{f'[{lo:.1%}, {hi:.1%}]':<24}{p:>9.4f}  {j}")
    if "P1" in res:
        k, n, p, _ = res["P1"]
        print("\n判据（预注册 plans/37 §2）：")
        if p < .05:
            print("  P1 显著 ⇒ **工具分辨力成立** ⇒ R5/R6 的「无差异」是关于臂的真结论。")
        elif 5 <= k <= 7:
            print("  P1 ≈ 随机 ⇒ **工具在伪作 vs 伪作上没有分辨力** ⇒ 作废 R5/R6「无差异」的解释力；")
            print("  M-B 的 2B 部分回退：只能声称「4 选 1 在饱和区无信息」，不能声称「形态① 给出配对结论」。")
            print("  下一轮必须先修工具（加长摘录 / 三选一带真人锚 / 换判者档位）。")
        else:
            print("  P1 边缘 ⇒ 记「部分」，分辨力弱。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--tier", default="deepseek-flash")
    ap.add_argument("--key-file", default="")
    ap.add_argument("--pace", type=float, default=2.0)
    ap.add_argument("--score", action="store_true")
    a = ap.parse_args()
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
