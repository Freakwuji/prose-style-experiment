"""新指标的跨进程复现检查：句长分布 shares（≤8/9–39/≥40）与对话占比。

纪律要求（`plans/249`）：任何新指标写进结论前必须验跨进程可复现。
做法：以 3 个 PYTHONHASHSEED 子进程各算一次签名，比对。

用法：python -X utf8 code/qq_repro_shape.py
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POOL = ROOT / "results" / "pool_n19"
CJK = re.compile(r"[\u4e00-\u9fff]")
SENT = re.compile(r"[。！？]+")
QUOTE = re.compile(r"[「『“\"]([^」』”\"]{1,400})[」』”\"]")
TAG = "p89_tail_200"


def sig() -> str:
    lens, dial, cjk_t = [], 0, 0
    for f in sorted((POOL / TAG).glob("*.md")):
        t = f.read_text(encoding="utf-8-sig")
        cjk_t += len(CJK.findall(t))
        dial += sum(len(CJK.findall(q)) for q in QUOTE.findall(t))
        for s in SENT.split(t):
            n = len(CJK.findall(s))
            if n >= 2:
                lens.append(n)
    a = sorted(lens)
    short = sum(1 for n in a if n <= 8) / len(a) * 100
    long_ = sum(1 for n in a if n >= 40) / len(a) * 100
    mid = 100 - short - long_
    d = 100.0 * dial / max(cjk_t, 1)
    blob = "%.4f|%.4f|%.4f|%.4f|%d" % (short, mid, long_, d, len(a))
    return hashlib.sha256(blob.encode()).hexdigest()[:16] + "  " + blob


def main() -> int:
    if os.environ.get("_CHILD"):
        print(sig())
        return 0
    out = {}
    for s in ("0", "1", "999"):
        env = dict(os.environ, PYTHONHASHSEED=s, _CHILD="1")
        r = subprocess.run([sys.executable, "-X", "utf8", __file__],
                           capture_output=True, text=True, env=env, cwd=str(ROOT))
        out[s] = (r.stdout.strip().splitlines() or ["<空>"])[-1]
        print("  seed=%-4s %s" % (s, out[s]))
    ok = len(set(out.values())) == 1
    print("\n句长分布/对话占比 ⇒ %s" % ("✅ 跨进程一致" if ok else "❌ 不一致"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
