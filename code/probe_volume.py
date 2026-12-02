# -*- coding: utf-8 -*-
"""体积偏置检验：**拼长压低 Δ** 是所有人都会遇到的，还是只有我这样？

方法：拿作者自己的参考窗口（`corpus_pools.json` 的 reference nums），
分别量「单窗口 Δ」与「4 窗口拼起来 Δ」。若作者自己的 Δ 也随体积大幅下降，
那么「按臂聚合」这条口径就不能用来判 1a——它对任何臂都放水。

用法：python code/probe_volume.py
只读。
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import delta, n_chars  # noqa: E402

V, MU, SD = RB.profile()
RES = ROOT / "results"


def main() -> int:
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    src = RB.SRC.read_text(encoding="utf-8-sig", errors="replace")
    _, works, _ = RB.split_works(src)
    by = {w["num"]: w for w in works}
    wins = RB.author_windows(pools["reference"]["nums"], by)
    texts = [w["text"] if isinstance(w, dict) else w for w in wins]
    texts = [t for t in texts if isinstance(t, str) and t.strip()]
    print(f"作者参考窗口 n={len(texts)}")

    singles = [delta(t, V, MU, SD) for t in texts]
    print(f"  单窗口 Δ：中位 {st.median(singles):.3f}  "
          f"P25 {sorted(singles)[len(singles)//4]:.3f}  "
          f"P75 {sorted(singles)[len(singles)*3//4]:.3f}")

    for k in (2, 4, 8):
        pooled = [delta("\n\n".join(texts[i:i + k]), V, MU, SD)
                  for i in range(0, len(texts) - k + 1, k)]
        print(f"  {k} 窗口拼起来（{n_chars(chr(10).join(texts[:k]))} 汉字级）："
              f"Δ 中位 {st.median(pooled):.3f}   n={len(pooled)}")
    print("\n若作者自己的 Δ 也随体积下降，则「按臂聚合」不能作为判据（对任何臂都放水）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
