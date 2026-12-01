# -*- coding: utf-8 -*-
"""正反双版本配对包（修位置偏差 + 修判者同质化）。

上一轮的两个流程缺陷与这里的对应关系：
  · 位置偏差：p12 控制题 12/12 选甲、p13 8/10 选乙，单个包里位置效应巨大。
    → 每一对都做成**两份**：`变体在甲` 与 `变体在乙`，分给不同判者。
      位置效应在求和时精确抵消，不再需要 K-vs-K 控制题。
  · 判者同质化：同一路由 + 思考模式不吃 temperature，判者会给出完全相同的答案向量。
    → 每位判者只拿**两份不同的题**（不是同一批题），逼出独立判断；评分时报告
      **有效判者数**（不同答案向量的个数）而不是名义人数。

用法：python code/make_pairs_balanced.py r14bal r14 E m1,m2
产出：evals/blind/<tag>/q01..q16.txt；键 → results/blind_keys/<tag>.json（含 assign 分配表）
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
from metrics import n_chars                                          # noqa: E402

RES = ROOT / "results"
SEED = 20261215
LAB = ["甲", "乙"]

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def norm(t: str) -> str:
    t = t.replace("「", "“").replace("」", "”")
    if '"' in t:
        out, op = [], True
        for ch in t:
            if ch == '"':
                out.append("“" if op else "”"); op = not op
            else:
                out.append(ch)
        t = "".join(out)
    return t


def load(batch: str, arm: str) -> dict[str, str]:
    d = RES / f"samples_{batch}"
    out = {}
    for f in sorted(d.glob(f"s*{arm.lower()}*.md")):
        m = re.match(r"(s\d)", f.stem)
        if m:
            out[m.group(1)] = norm(f.read_text(encoding="utf-8", errors="replace"))
    return out


INSTR_HEAD = """下面先给一段【参照】：已出版小说里的原文（扫描件，可能有个别错字，请忽略）。
再给两段仿写【甲】【乙】。

请判断：**哪一段更接近参照的写法**？只比文体——分句长短与逗号密度、句子长短的变化、
每段多长、虚词与动作词的用法、修辞的克制程度、引号与破折号的习惯。
不要因为错字、断行、内容是否有趣来判断。

只回答一个标签：甲 或 乙。理由一行，二十字以内。
"""


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "r14bal"
    new_batch = sys.argv[2] if len(sys.argv) > 2 else "r14"
    base_batch = sys.argv[3] if len(sys.argv) > 3 else "r7"
    variants = (sys.argv[4] if len(sys.argv) > 4 else "m1,m2").split(",")
    rng = random.Random(SEED)

    base = load(base_batch, "e")
    BL = ROOT / "evals" / "blind" / tag
    BL.mkdir(parents=True, exist_ok=True)
    for p in BL.glob("q*.txt"):
        p.unlink()

    packets, key = [], {}
    qi = 0
    for v in variants:
        new = load(new_batch, v)
        for sid in ("s1", "s2", "s3", "s4"):
            if sid not in new or sid not in base:
                print(f"!! {v} {sid} 缺样本文本"); continue
            ref = clean((SRC_DIR / f"{sid}.txt").read_text(encoding="utf-8", errors="replace"))
            for order in (0, 1):          # 0=变体在甲  1=变体在乙
                qi += 1
                qid = f"q{qi:02d}"
                a, b = (new[sid], base[sid]) if order == 0 else (base[sid], new[sid])
                vlabel = "甲" if order == 0 else "乙"
                (BL / f"{qid}.txt").write_text(
                    INSTR_HEAD + f"\n【参照】\n{ref}\n\n【甲】\n{a}\n\n【乙】\n{b}\n",
                    encoding="utf-8")
                key[qid] = {"variant": v, "scene": sid, "order": order,
                            "var_label": vlabel, "chars": {"甲": n_chars(a), "乙": n_chars(b)}}
                packets.append(qid)
    if not packets:
        print("!! 没有可比的包"); return 1

    # 分配：每位判者拿**不同场景**的两题，且一题变体在甲、一题变体在乙。
    # 这样同一位判者内部也能看出自己的位置偏好，且不会看到同一对的正反两面。
    o0 = [q for q in packets if key[q]["order"] == 0]
    o1 = [q for q in packets if key[q]["order"] == 1]
    n = min(len(o0), len(o1))
    if n == 0:
        print("!! 只有一种顺序，位置效应无法抵消"); return 1
    assign = {f"j{k+1}": [o0[k], o1[(k + 1) % n]] for k in range(n)}
    key["_assign"] = assign
    kp = RES / "blind_keys"
    kp.mkdir(parents=True, exist_ok=True)
    (kp / f"{tag}.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(packets)} 包（{len(variants)} 变体 × 4 场景 × 2 顺序）→ {BL}")
    print(f"判者 {len(assign)} 位，每人 2 题：")
    for j, qs in assign.items():
        print(f"  {j}: {qs[0]}({key[qs[0]]['variant']}/{key[qs[0]]['scene']}/变体在{key[qs[0]]['var_label']})  "
              f"{qs[1]}({key[qs[1]]['variant']}/{key[qs[1]]['scene']}/变体在{key[qs[1]]['var_label']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
