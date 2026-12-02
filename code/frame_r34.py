# -*- coding: utf-8 -*-
"""R11：换掉问句里的目标作者，看判者到底在比什么。

素材与 R5 ctrl 相同（真人① vs r27·t，自然结构 480 汉字，12 对），只换问句：
  F1 目标作者换成「韩松」 → 若仍挑真人，说明判者比的是「真人 vs 生成」而非作者匹配
  F2 问「更可能出自已发表出版物」 → 检验「出版物感」这个共同因子

用法：
    python code/frame_r34.py --run --key-file <key>
    python code/frame_r34.py --score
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
OUT = ROOT / "results" / "judge_r34.json"
FRAMES = {
    "F1": "这两段里，哪一段的文风更接近韩松？只输出一个字母（A/B）：",
    "F2": "这两段里，哪一段更可能出自已发表的出版物（而非 AI 生成）？只输出一个字母（A/B）：",
}
BASELINE = {"F0": "这两段里，哪一段更接近刘慈欣的文风？只输出一个字母（A/B）："}


def pairs() -> list[tuple[str, str, str]]:
    out = []
    for qn in range(1, 13):
        qid = f"q{qn:02d}"
        out.append((qid, str(SRC / f"r27b_{qid}_0.md"), str(SRC / f"r27b_{qid}_3.md")))
    return out


def run(tier: str, key: str, pace: float) -> int:
    doc = {"tag": "r34", "tier": tier, "frames": FRAMES, "answers": {}}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") != "r34":
            raise SystemExit(f"!! {OUT.name} 不是本任务产物")
        doc = old
    for fk, q in FRAMES.items():
        for qid, real, fake in pairs():
            k = f"{fk}|{qid}"
            if (doc["answers"].get(k) or {}).get("letter") in list("AB"):
                continue
            a = Path(real).read_text(encoding="utf-8")
            b = Path(fake).read_text(encoding="utf-8")
            flip = random.Random(zlib.crc32(k.encode())).random() < 0.5
            A, B = (b, a) if flip else (a, b)
            raw = ask(tier, key, A, B, q, pace)
            m = re.search(r"[AB]", raw.upper())
            let = m.group(0) if m else "?"
            real_picked = None if let == "?" else ((let == "B") if flip else (let == "A"))
            doc["answers"][k] = {"letter": let, "flipped": flip, "real_picked": real_picked}
            print(f"  {k} {let} → {'真人' if real_picked else ('伪作' if real_picked is False else '?')}")
            OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(pace)
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return score()


def score() -> int:
    doc = json.loads(OUT.read_text(encoding="utf-8"))
    print(f"\n=== R11 换目标作者（判者 {doc['tier']}）===")
    print("基线：F0（问刘慈欣）= 10/12 = 83.3%，p=0.039  [来自 R5 ctrl，同素材同结构]")
    print(f"{'框架':<6}{'真人被选':<20}{'Wilson':<24}{'二项 p':>9}  判定")
    for fk, q in doc["frames"].items():
        vals = [bool(v["real_picked"]) for k, v in doc["answers"].items()
                if k.startswith(fk + "|") and v.get("real_picked") is not None]
        n, k = len(vals), sum(vals)
        lo, hi = wilson(k, n)
        p = binom_two(k, n)
        if k >= 10 and p < .05:
            j = "**仍挑真人 ⇒ 判者不是在比作者**" if fk == "F1" else "出版物体感强"
        elif 5 <= k <= 7:
            j = "≈随机 ⇒ 判者确实在做作者特异匹配" if fk == "F1" else "≈随机"
        else:
            j = "部分（8/12 或 4/12），不下结论"
        print(f"{fk:<6}{f'{k}/{n} = {k/n:.1%}':<20}{f'[{lo:.1%}, {hi:.1%}]':<24}{p:>9.4f}  {j}")
    print("\n读法（预注册 plans/35 §2）：")
    print("  F1 ≥10/12 ⇒ 把目标作者换成韩松，判者仍挑真刘慈欣 ⇒ 2A/2B 的分数不得再解释为「识别刘慈欣文风」。")
    print("  F1 5–7/12 ⇒ 判者做作者特异匹配，现有解释成立。")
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
