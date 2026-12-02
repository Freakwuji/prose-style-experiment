# -*- coding: utf-8 -*-
"""（a）/（b）判别：用与 run_batch 完全相同的参考池与 Delta，量一遍旧臂（r25 等）。

只读，不写盘。用法：python code/delta_probe.py samples_r25 samples_r13 ...
"""
import io
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import delta, features, n_chars  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    vocab, mu, sd = RB.profile()
    print(f"参考池窗口 n={len(mu)} 维词表={len(vocab)}（与 r26 批次同一池）")
    print(f"{'臂':<16}{'n':>4}{'中位':>8}{'最小':>8}{'最大':>8}{'≤0.885':>9}")
    for name in sys.argv[1:]:
        d = RB.RES / name
        if not d.is_dir():
            print(f"!! 无此目录 {name}")
            continue
        vals = []
        for p in sorted(d.glob("*.md")) + sorted(d.glob("*.txt")):
            t = p.read_text(encoding="utf-8", errors="replace")
            if n_chars(t) < 300:
                continue
            vals.append(delta(t, vocab, mu, sd))
        if not vals:
            print(f"!! {name} 无可用样本")
            continue
        ok = sum(1 for v in vals if v <= 0.885)
        print(f"{name:<16}{len(vals):>4}{st.median(vals):>8.3f}"
              f"{min(vals):>8.3f}{max(vals):>8.3f}{ok:>9}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
