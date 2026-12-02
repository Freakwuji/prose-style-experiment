# -*- coding: utf-8 -*-
"""1c 自检（分半）与 4 对称性。两条判据此前从未对本项目任何臂施加。

1c 的操作化（明写，不代表原判据的唯一读法）：
    把一条臂的样本按奇偶分两半，各自算臂级判定（中位 Δ ≤0.885），
    两半结论一致 = 该臂分半自检通过；统计通过率。
4 对称性的操作化：
    Δ 是「到画像的距离」。用**我的样本**建画像，去量**作者窗口**，
    若作者的 Δ 也远大于 0.885，则 1a 这个阈值不是对称的——
    它只在「作者当参考」这一个方向上 calibrate 过。

用法：python code/gate1c_sym.py
只读。
"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import run_batch as RB  # noqa: E402
from batch import delta, delta_profile  # noqa: E402
from gate_calibration import author_windows  # noqa: E402

V, MU, SD = RB.profile()
THRESH = 0.885
ARMS = {
    "N4(r26)": ["samples_r26"],
    "N6(r36+r38)": ["samples_r36", "samples_r38"],
    "N6-blind(r39)": ["samples_r39"],
    "N6-rule(r41)": ["samples_r41"],
    "N7(r46)": ["samples_r46"],
    "N4L(r31)": ["samples_r31"],
    "N4c(r32+33+34)": ["samples_r32", "samples_r33", "samples_r34"],
}


def load(dirs):
    out = []
    for d in dirs:
        for p in sorted((ROOT / "results" / d).glob("*.md")):
            out.append(p.read_text(encoding="utf-8-sig"))
    return out


def main() -> int:
    print("=== 1c 分半自检（奇偶各半，各自判「中位 Δ ≤0.885」）===\n")
    print(f"{'臂':20s} {'n':>3s} {'半A中位':>8s} {'半B中位':>8s}  一致?")
    agree = tot = 0
    for arm, dirs in ARMS.items():
        ts = load(dirs)
        if len(ts) < 4:
            print(f"{arm:20s} {len(ts):3d}       —        —   （n<4 不判）")
            continue
        a = [delta(t, V, MU, SD) for t in ts[0::2]]
        b = [delta(t, V, MU, SD) for t in ts[1::2]]
        ma, mb = st.median(a), st.median(b)
        same = (ma <= THRESH) == (mb <= THRESH)
        agree += same
        tot += 1
        print(f"{arm:20s} {len(ts):3d} {ma:8.3f} {mb:8.3f}  {'是' if same else '否'}")
    print(f"\n分半一致 {agree}/{tot} = {agree/tot:.0%}（1c 要求 ≥90%）")

    print("\n=== 4 对称性（反向：用我的画像去量作者）===\n")
    mytexts = load(["samples_r36", "samples_r38"])
    mmu, msd = delta_profile(mytexts, V)
    tiny6 = [V[i] for i, v in enumerate(msd) if v < 0.1 * SD[i]]
    print(f"用 N6 六份建画像：{len(tiny6)}/60 维的 sd 小于作者 sd 的十分之一")
    print(f"  → {tiny6}")
    print(f"  最小 sd = {min(msd):.6f}")
    print("→ Δ 里 sd 是除数：sd 极小的维会把 |x-mu| 放大成天文数字，「反向」量法失效。\n")
    pool = load(["samples_r26", "samples_r31", "samples_r32", "samples_r33",
                 "samples_r34", "samples_r36", "samples_r38", "samples_r39",
                 "samples_r41"])
    from gate_calibration import CJK, MIN_CJK, WIN
    joined = "\n\n".join(pool)
    blocks_me = [joined[i:i + WIN] for i in range(0, len(joined) - WIN, WIN)]
    blocks_me = [b for b in blocks_me if len(CJK.findall(b)) / WIN >= MIN_CJK]
    pmu, psd = delta_profile(blocks_me, V)
    tiny_all = [V[i] for i, v in enumerate(psd) if v < 0.1 * SD[i]]
    print(f"改用全部样本拼块建画像：我的块 n={len(blocks_me)}，"
          f"sd<作者1/10 的维 {len(tiny_all)} 个")
    print(f"  → {tiny_all}")
    corpus = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    raw = corpus.read_text(encoding="utf-8", errors="ignore")
    blocks = []
    for i in range(0, len(raw) - WIN, WIN):
        c = raw[i:i + WIN]
        if len(CJK.findall(c)) / WIN < MIN_CJK:
            continue
        if c.count("\n") < 3:
            continue
        blocks.append(c)
    if len(blocks) > 120:
        step = len(blocks) / 120
        blocks = [blocks[int(k * step)] for k in range(120)]
    ds = [delta(t, V, pmu, psd) for t in blocks]
    print(f"\n作者块 n={len(ds)} 在我的块画像下：Δ 中位 {st.median(ds):,.1f}"
          f"（量纲失衡，只作「不可比」的证物，不与 0.885 比大小）")
    mine = [delta(t, V, MU, SD) for t in mytexts]
    print(f"同一批我的样本在作者画像下：Δ 中位 {st.median(mine):.3f}")
    print("\n结论：4 对称性在本度量上**不成立**——Δ 用参考侧 sd 归一，")
    print("换边以后量纲由小 sd 维支配，两个方向给的数不同源。")
    print("所以 1a 的 0.885 只在「作者当参考」方向校准过，不能反过来当「谁像谁」的判据。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
