# -*- coding: utf-8 -*-
"""一条命令评一批：生成契约 → 三轴/六轴 → Burrows's Delta。

用法：python code/run_batch.py samples_reg21 "第 28 条 · 控「而」" [--no-ready]

比 ev_regN 时代多三件事：
  1. 先跑生成契约（_ready.json + sha256），不合格整批判 FAIL，不出结果；
  2. 每根轴强制双侧区间，触底自动标「不可分辨」；
  3. 顺手给出每份样本的 Delta（对作者参考池画像），这是第一判据。
"""
from __future__ import annotations

import json
import sys
import statistics as st
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from metrics import n_chars, paragraphs                      # noqa: E402
import corpus_pools as cp                                    # noqa: E402
from split_liucixin import SRC, split_works                  # noqa: E402
from batch import (MAIN_AXES, AXES, check_ready, delta,      # noqa: E402
                   delta_profile, evaluate, features, mfw_profile)

RES = Path(__file__).resolve().parent.parent / "results"
_CACHE = RES / "author_profile.json"


def author_windows(nums, by):
    out = []
    for num in nums:
        body, _ = cp.clean(by[num]["body"], num)
        buf = ""
        for p in paragraphs(body):
            buf = (buf + "\n" + p) if buf else p
            if n_chars(buf) >= 700:
                if n_chars(buf) <= 1300:
                    out.append(buf)
                buf = ""
    return out


def profile():
    if _CACHE.exists():
        d = json.loads(_CACHE.read_text(encoding="utf-8"))
        if d.get("n_ref", 0) > 0:
            return d["vocab"], d["mu"], d["sd"]
    pools = json.loads((RES / "corpus_pools.json").read_text(encoding="utf-8"))["pools"]
    _, works, _ = split_works(SRC.read_text(encoding="utf-8-sig", errors="replace"))
    by = {w["num"]: w for w in works}
    ref = author_windows(pools["reference"]["nums"], by)
    vocab = mfw_profile(ref, 60)
    mu, sd = delta_profile(ref, vocab)
    _CACHE.write_text(json.dumps({"vocab": vocab, "mu": mu, "sd": sd,
                                  "n_ref": len(ref)}, ensure_ascii=False),
                      encoding="utf-8")
    return vocab, mu, sd


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    name, title = sys.argv[1], sys.argv[2]
    use_ready = "--no-ready" not in sys.argv
    d = RES / name
    mp = d / "_meta.json"
    if not mp.exists():
        mp = RES / name.replace("samples_", "prompts_") / "_meta.json"
    meta = json.loads(mp.read_text(encoding="utf-8"))

    problems = check_ready(d) if use_ready else []
    if problems:
        print("!! 生成契约不通过，整批判 FAIL：")
        for x in problems:
            print("   -", x)
        return 2

    vocab, mu, sd = profile()
    out = evaluate(d, {k: v["arm"] for k, v in meta.items()}, MAIN_AXES, title,
                   ready=False)
    if not out.get("ok"):
        return 2

    print()
    print("Burrows's Delta（作者参考池画像；作者留出窗口中位 0.750）")
    dl = {}
    for stem, (arm, f, t) in out["rows"].items():
        dl[stem] = (arm, delta(t, vocab, mu, sd))
        print(f"  {stem:<10}{arm:>4}  Delta {dl[stem][1]:.3f}")
    by = {}
    for stem, (arm, v) in dl.items():
        by.setdefault(arm, []).append(v)
    print()
    for arm in sorted(by):
        v = by[arm]
        print(f"  {arm} n={len(v)}  Delta 中位 {st.median(v):.3f}  "
              f"最小 {min(v):.3f} 最大 {max(v):.3f}")
    best = min(dl, key=lambda k: dl[k][1])
    print(f"\n  本批 Delta 最小：{best}（{dl[best][1]:.3f}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
