# -*- coding: utf-8 -*-
"""R13（R12 的直接跟进）：带锚段的三元任务，检查"给真人锚"能否让两伪作比较出分辨力。

每题给：真人锚段（刘慈欣原文 480 字）+ 伪作A（r27·c）+ 伪作B（r27·t），问：
「先给出一段刘慈欣原文作为参照；下面两段是对同一场景的续写，哪一段更接近参照段的文风？」

零生成，12 次调用。这是**工具分辨力诊断**，不是判据变更。
用法：python code/anchor_r36.py --run --key-file <key>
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

SRC = ROOT / "results" / "excerpts_r27b"
OUT = ROOT / "results" / "judge_r36.json"
Q = ("先给出一段刘慈欣原文作为【参照】。下面【甲】【乙】两段是对同一场景的续写。"
     "哪一段的文风更接近【参照】段？只输出一个字母（A 或 B）：")


def build_prompt(anchor: str, a: str, b: str) -> str:
    return (f"【参照】\n{anchor.strip()}\n\n【甲】\n{a.strip()}\n\n【乙】\n{b.strip()}\n\n{Q}")


def run(tier: str, key: str, pace: float) -> int:
    doc = {"tag": "r36", "tier": tier, "question": Q, "answers": {},
           "note": "带真人锚段的三元任务：锚=刘慈欣原文，两伪作=c vs t；诊断工具分辨力。"}
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old.get("tag") != "r36":
            raise SystemExit(f"!! {OUT.name} 不是本任务产物")
        doc = old
    for qn in range(1, 13):
        qid = f"q{qn:02d}"
        k = qid
        if (doc["answers"].get(k) or {}).get("letter") in list("AB"):
            continue
        anchor = (SRC / f"r27b_{qid}_0.md").read_text(encoding="utf-8")
        ca = (SRC / f"r27b_{qid}_2.md").read_text(encoding="utf-8")   # c 臂
        tb = (SRC / f"r27b_{qid}_3.md").read_text(encoding="utf-8")   # t 臂
        flip = random.Random(zlib.crc32(k.encode())).random() < 0.5
        A, B = (tb, ca) if flip else (ca, tb)
        # 直接拼 prompt（ask() 只接受两段，这里自定义）
        import urllib.request
        from pair_r27b import API, EFFORT, SYS
        body = json.dumps({"model": tier, "temperature": 0, "reasoning_effort": EFFORT,
                           "max_tokens": 32,
                           "messages": [{"role": "system", "content": SYS},
                                        {"role": "user", "content": build_prompt(anchor, A, B)}]},
                          ensure_ascii=False).encode("utf-8")
        raw = ""
        for attempt in range(5):
            try:
                req = urllib.request.Request(
                    API, data=body, headers={"Authorization": f"Bearer {key}",
                                             "Content-Type": "application/json; charset=utf-8"})
                with urllib.request.urlopen(req, timeout=240) as r:
                    raw = (json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"] or "").strip()
                break
            except Exception as e:                       # noqa: BLE001
                wait = max(2.0 * (attempt + 1), 65.0 if "429" in str(e) else 0)
                print(f"      … 重试（{wait:.0f}s）{type(e).__name__}")
                time.sleep(wait)
        m = re.search(r"[AB]", raw.upper())
        let = m.group(0) if m else "?"
        # A=甲（未翻转时是 c）；选 A 且未翻转 → c 被选
        c_picked = None if let == "?" else ((let == "A") if not flip else (let == "B"))
        doc["answers"][k] = {"letter": let, "flipped": flip, "c_picked": c_picked}
        print(f"  {k} {let} → {'c 臂' if c_picked else ('t 臂' if c_picked is False else '?')}")
        OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(pace)
    print(f"\n→ {OUT.relative_to(ROOT)}")
    return score()


def score() -> int:
    doc = json.loads(OUT.read_text(encoding="utf-8"))
    vals = [bool(v["c_picked"]) for v in doc["answers"].values() if v.get("c_picked") is not None]
    n, k = len(vals), sum(vals)
    lo, hi = wilson(k, n)
    p = binom_two(k, n)
    print(f"\n=== R13 带锚段三元任务（判者 {doc['tier']}）===")
    print(f"c 臂被选：{k}/{n} = {k/n:.1%} [{lo:.1%}, {hi:.1%}]  p={p:.4f}")
    print("对照：不带锚的二臂互比（R5）= 41.7% / 58.3%，均 p≥0.39（无分辨力）；最大对比（R12 P1）= 8/12，p=0.39。")
    if p < .05:
        print("判定：**带锚后出现显著偏好 ⇒ 锚段给了判者可用的梯度**（值得做成判据形态，须 §V3.9）")
    else:
        print("判定：**带锚也无显著偏好 ⇒ 判者对两伪作之间确实没有梯度**，不是任务形态问题")
    print("⚠ 12 项、单档位、c/t 各仅 4 份独立素材轮转。")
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
