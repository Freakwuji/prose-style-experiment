# -*- coding: utf-8 -*-
"""单字命中值不值：把「L=1 首位相同」这条规则拿掉会怎样？

`plans/80` 的 6 个真人假阳性共 20 处触发点，其中 **12 处是单字**、且多是虚词邻接
（就‖就是、随‖随便、他‖他一、向‖向着）。于是问一个可验证的问题：

    只保留「≥2 字重合」（vf2），人类误杀与机器命中各掉多少？

用法：python -X utf8 code/probe_anad_vf2.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G                       # noqa: E402
import h_band as HB                         # noqa: E402
import probe_anad_axis as AX                # noqa: E402
import repetition_probe as R                # noqa: E402
from probe_anad_strict import window_texts  # noqa: E402
from probe_anad_vf import rate_vf           # noqa: E402

CJK = G.CJK
THRESH = [2.5, 3.0, 3.5, 5.0, 8.0]
LIU_TXT = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
POOLS = (("刘慈欣", None, None), ("何夕", AX.HEXI, HB.load_files),
         ("王晋康", AX.WANG, HB.load_sections), ("韩松", AX.HAN, HB.load_sections))
R101 = {"h6-p1a": "results/eval_texts_h6/p1a.md"}


def hits_vf2(text: str) -> int:
    """只数 ≥2 字的重合（去掉单字首位相同）。"""
    h = 0
    for s in R.sentences(text):
        cs = R.clauses(s)
        for a, b in zip(cs, cs[1:]):
            if not a or not b or not ("\u4e00" <= a[-1] <= "\u9fff"):
                continue
            best = 0
            for L in range(2, min(len(a), len(b)) + 1):
                if a[-L:] == b[:L]:
                    best = L
            if best >= 2:
                h += 1
    return h


def rf2(text: str) -> float:
    return hits_vf2(text) * 1000.0 / max(len(CJK.findall(text)), 1)


def main() -> int:
    hum1, hum2 = [], []
    for nm, d, loader in POOLS:
        if nm == "刘慈欣":
            txt = LIU_TXT.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        else:
            txt = "\n".join(t for _, t in loader(d))
        for w in window_texts(txt, 200 if nm == "刘慈欣" else 120):
            hum1.append(rate_vf(w))
            hum2.append(rf2(w))
    print("真人窗口 %d 个" % len(hum1))

    mach1, mach2 = [], []
    for f in sorted(ROOT.glob("results/samples_*/*.md")):
        t = f.read_text(encoding="utf-8", errors="replace")
        if len(CJK.findall(t)) < 300:
            continue
        mach1.append(rate_vf(t))
        mach2.append(rf2(t))
    print("机器样本 %d 份" % len(mach1))

    print("\n%-6s %22s %22s" % ("阈值", "vf（现口径）误杀/命中", "vf2（≥2字）误杀/命中"))
    rows = []
    for thr in THRESH:
        a = 100.0 * sum(1 for x in hum1 if x > thr) / len(hum1)
        b = 100.0 * sum(1 for x in mach1 if x > thr) / len(mach1)
        c = 100.0 * sum(1 for x in hum2 if x > thr) / len(hum2)
        d = 100.0 * sum(1 for x in mach2 if x > thr) / len(mach2)
        rows.append({"thr": thr, "vf_fr": round(a, 1), "vf_hit": round(b, 1),
                     "vf2_fr": round(c, 1), "vf2_hit": round(d, 1)})
        print("%-6.1f %10.1f%% / %8.1f%% %12.1f%% / %8.1f%%" % (thr, a, b, c, d))

    print("\nR101/h6 点名的段：")
    for nm, rel in R101.items():
        f = ROOT / rel
        if f.exists():
            t = f.read_text(encoding="utf-8", errors="replace")
            print("  %-8s vf %.2f‰ → vf2 %.2f‰" % (nm, rate_vf(t), rf2(t)))

    print("\n读法：vf2 若把人类误杀压到 ≤0.5% 而机器命中只掉几个点，说明单字规则是噪声来源；")
    print("      若机器命中掉太多（R101 落到 8‰ 以下），则不能删——它就是召回的主力。")

    (ROOT / "results" / "anad_vf2.json").write_text(
        json.dumps({"rows": rows, "n_human": len(hum1), "n_machine": len(mach1)},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/anad_vf2.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
