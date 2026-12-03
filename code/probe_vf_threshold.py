# -*- coding: utf-8 -*-
"""词级口径（v3.15-f）的阈值曲线：在不同阈值上，人类误杀率与机器命中率各是多少。

登记前最后一块证据。人类侧 = 四位作家池共 480 个 1000 字窗口；
机器侧 = `results/samples_*/*.md` 全部 ≥300 汉字样本。

读法：好的阈值应当让「人类误杀」低（<2%），同时机器命中不要低到没有意义（≫10%）。

用法：python -X utf8 code/probe_vf_threshold.py [--json results/anad_vf_threshold.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G                 # noqa: E402
import h_band as HB                   # noqa: E402
import probe_anad_axis as AX          # noqa: E402
from probe_anad_vf import rate_vf     # noqa: E402
from probe_anad_strict import rate_strict, window_texts   # noqa: E402

CJK = G.CJK
THRESH = [2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 5.35, 6.0, 7.0, 8.0, 10.0, 12.0]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="results/anad_vf_threshold.json")
    a = ap.parse_args()

    hum, hum_s = [], []
    for nm, d, loader in (("刘慈欣", None, None), ("何夕", AX.HEXI, HB.load_files),
                          ("王晋康", AX.WANG, None), ("韩松", AX.HAN, None)):
        if d is None:
            f = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
            wins = window_texts(f.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n"), 120)
        else:
            works = loader(d) if loader else HB.load_sections(d)
            works, _ = HB.dedupe(works)
            txt = "\n".join(t for _, t in works)
            wins = window_texts(txt, 120)
        for w in wins:
            hum.append(rate_vf(w))
            hum_s.append(rate_strict(w))
        print("%s：%d 窗口" % (nm, len(wins)))

    mach, mach_s = [], []
    for f in sorted(ROOT.glob("results/samples_*/*.md")):
        t = f.read_text(encoding="utf-8", errors="replace")
        if len(CJK.findall(t)) < 300:
            continue
        mach.append(rate_vf(t))
        mach_s.append(rate_strict(t))
    print("机器样本：%d 份（≥300 汉字）" % len(mach))

    print("\n阈值曲线（人类 480 窗口 / 机器 %d 份）：" % len(mach))
    print("%6s %14s %14s %14s" % ("阈值", "词级 人误杀", "词级 机器命中", "严格 人误杀"))
    rows = []
    for thr in THRESH:
        fr = 100.0 * sum(1 for x in hum if x > thr) / len(hum)
        hr = 100.0 * sum(1 for x in mach if x > thr) / len(mach)
        fr_s = 100.0 * sum(1 for x in hum_s if x > thr) / len(hum_s)
        rows.append({"thr": thr, "human_fr_word": round(fr, 1),
                     "machine_hit_word": round(hr, 1), "human_fr_strict": round(fr_s, 1)})
        print("%6.1f %13.1f%% %13.1f%% %13.1f%%" % (thr, fr, hr, fr_s))

    print("\n解读：")
    pick = [r for r in rows if r["human_fr_word"] <= 2.0 and r["machine_hit_word"] >= 15]
    if pick:
        best = pick[0]
        print("  满足「人类误杀 ≤2%% 且机器命中 ≥15%%」的最低阈值：**%.1f**（误杀 %.1f%%、命中 %.1f%%）" % (
            best["thr"], best["human_fr_word"], best["machine_hit_word"]))
    else:
        print("  没有阈值同时满足两条，需要重新权衡（把条件放宽或接受更高误杀）")
    print("  参考：真人锚点（四篇 h6/h7 用的节选）词级最高 0.97，任何 ≥2.0 的阈值都不误杀它们。")

    (ROOT / a.json).write_text(json.dumps({"rows": rows, "n_human": len(hum), "n_machine": len(mach)},
                                          ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
