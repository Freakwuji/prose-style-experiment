# -*- coding: utf-8 -*-
"""位置对照集：同 30 对文本，人写所在侧随机化，检验判官是否只是跟着位置模式走。

用法：python -X utf8 code/make_pair_control.py --json
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SRC = ROOT / "results" / "judge_pair_inputs.json"
OUT = ROOT / "results" / "judge_pair_inputs2.json"
SEED = 987654321


def main() -> int:
    ap = __import__("argparse").ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.parse_args()
    rng = random.Random(SEED)
    src = json.loads(SRC.read_text(encoding="utf-8"))
    pairs = []
    flips = 0
    for p in src["pairs"]:
        a, b, hs = p["A"], p["B"], p["human_side"]
        if rng.random() < 0.5:
            a, b = b, a
            hs = "B" if hs == "A" else "A"
            flips += 1
        pairs.append({"pid": p["pid"], "kind": p["kind"], "A": a, "B": b, "human_side": hs})
    OUT.write_text(json.dumps({"n": len(pairs), "pairs": pairs}, ensure_ascii=False, indent=1),
                   encoding="utf-8", newline="")
    hb = [p["human_side"] for p in pairs]
    print("wrote %d pairs -> results/judge_pair_inputs2.json（翻转 %d 对）" % (len(pairs), flips))
    print("   人写在 A 侧：%d 对；在 B 侧：%d 对" % (hb.count("A"), hb.count("B")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
