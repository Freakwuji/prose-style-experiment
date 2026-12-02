# -*- coding: utf-8 -*-
"""R106：A/A 对照——两段完全相同（同文）时判者怎么答。

如果同文仍有 80%+ 答 A，那么「位置主导」的三组结果就有了共同解释：
判者对**可比文本**的默认回答是 A，而不是在比较内容。
3 组同文 × 双向 × 2 重复 = 12 次。

用法：python code/r106_aa.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import program_r53 as P                                    # noqa: E402

STORE = ROOT / "results" / "r106_aa.json"
CAP = 512
FRAME = "L"
SAMPLES = [
    ROOT / "results" / "samples_r105" / "s1k.md",
    ROOT / "results" / "samples_r105" / "s2k.md",
    ROOT / "results" / "samples_r147" / "ds_len_1.md",
]


def main() -> int:
    d = json.loads(STORE.read_text(encoding="utf-8")) if STORE.exists() else {"tag": "r106", "data": {}}
    rows = []
    for f in SAMPLES:
        text = f.read_text(encoding="utf-8-sig", errors="replace").strip()
        for order in ("AB", "BA"):
            for rep in range(2):
                ck = f"{f.stem}|{order}|{rep}"
                if ck in d["data"]:
                    rows.append((ck, d["data"][ck]))
                    continue
                prompt = f"{P.FRAMES[FRAME]}\n\n【A】\n{text}\n\n【B】\n{text}"
                pick = P.letter(P.ask(prompt, cap=CAP))
                d["data"][ck] = pick
                STORE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
                rows.append((ck, pick))
                print(f"{ck:26s} {pick}")
                time.sleep(1.2)

    a_cnt = sum(1 for _, p in rows if p == "A")
    b_cnt = sum(1 for _, p in rows if p == "B")
    print(f"\nA/A 同文 n={len(rows)}：答 A {a_cnt}，答 B {b_cnt}")
    for side in ("AB", "BA"):
        sub = [p for k, p in rows if f"|{side}|" in k]
        a = sum(1 for p in sub if p == "A")
        print(f"  {side} 位：答 A {a}/{len(sub)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
