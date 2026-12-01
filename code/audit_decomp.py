# -*- coding: utf-8 -*-
"""Delta 的解剖：每批中位样本里，哪个字贡献了多少。

用途：审计「一个批次的距离是不是一个字的距离」。
只读，零生成。用法：python code/audit_decomp.py
"""
from __future__ import annotations

import glob
import json
import os
import re
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from batch import _freqs                     # noqa: E402
from run_batch import profile                # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "results"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def contribs(t, vocab, mu, sd):
    f = _freqs(t, vocab)
    return [abs(f[i] - mu[i]) / sd[i] for i in range(len(vocab))]


def main():
    vocab, mu, sd = profile()
    print("每批中位样本的 Delta 与前三贡献字（贡献 = |z|/60）")
    print(f"{'批':<7}{'n':>3}{'Delta':>7}  前三贡献（字 z 占比）")
    for d in sorted(glob.glob(str(RES / "samples_reg*")),
                    key=lambda p: int(re.search(r"reg(\d+)", p).group(1))):
        b = re.search(r"(reg\d+)", d).group(1)
        mp = RES / f"prompts_{b}" / "_meta.json"
        if not mp.exists():
            continue
        meta = json.loads(mp.read_text(encoding="utf-8"))
        texts = []
        for stem in meta:
            p = Path(d) / f"{stem}.md"
            if p.exists():
                texts.append(p.read_text(encoding="utf-8", errors="replace"))
        if not texts:
            continue
        # 取中位样本
        cs = [(st.mean(contribs(t, vocab, mu, sd)), t) for t in texts]
        cs.sort(key=lambda x: x[0])
        mean_c, t = cs[len(cs) // 2]
        c = contribs(t, vocab, mu, sd)
        tot = sum(c)
        order = sorted(range(len(vocab)), key=lambda i: -c[i])
        top = "  ".join(f"{vocab[i]}{c[i] * 100 / tot:.0f}%"
                        for i in order[:3])
        rest = (tot - sum(c[i] for i in order[:1])) / len(vocab)
        print(f"{b:<7}{len(texts):>3}{mean_c:>7.3f}  {top}   | 去掉第一贡献后 Delta "
              f"{rest:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
