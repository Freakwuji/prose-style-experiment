"""配方臂的句子侧画像：长句比 / 段均长 / 连词率 / 句长CV（`plans/285` 用）。

复用 qq_sentence_d.stats 与 FEATS。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))

from qq_sentence_d import FEATS, stats  # noqa: E402

POOL = ROOT / "results" / "pool_n19"
OUT = ROOT / "results" / "qq_arm_sentence.json"
SHOW = ["句长均值", "句长CV", "长句比", "短句比", "段均长", "连词率", "对话占比", "逗号率"]
IDX = [FEATS.index(k) for k in SHOW]


def numkey(p: Path) -> int:
    m = re.search(r"c(\d+)\.md$", p.name)
    return int(m.group(1)) if m else 0


def main(argv: list[str]) -> int:
    tags = argv or ["s1_lean6_200", "s1_lean6_long2_200"]
    old = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:                              # noqa: BLE001
            old = {}
    print("%-22s %5s " % ("臂", "n") + " ".join("%8s" % k for k in SHOW))
    for tag in tags:
        fs = sorted((POOL / tag).glob("*.md"), key=numkey)
        if not fs:
            print("  跳过 %s（无文件）" % tag)
            continue
        arr = np.array([stats(p.read_text(encoding="utf-8-sig")) for p in fs], float)
        vals = {k: float(arr[:, i].mean()) for k, i in zip(SHOW, IDX)}
        old[tag] = {"n": len(fs), **vals}
        print("%-22s %5d " % (tag, len(fs)) + " ".join("%8.3f" % vals[k] for k in SHOW))
    OUT.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已更新 %s" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
