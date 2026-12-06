# -*- coding: utf-8 -*-
"""`plans/424`：headline「机器 ≪ 人类」的逐场景/逐题稳健性。零额外调用。

用法：python -X utf8 code/qa_scene_robust.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS              # noqa: E402
from qa_compare import wilson          # noqa: E402

POOL = ROOT / "results" / "pool_n19"
PAIRS = {
    1: ("a_p12_v2", "a_q2_s1_b"),
    2: ("a_p17_s2_base", "a_q2_s2_b"),
    3: ("a_p18_s3_base", "a_q2_s3_b"),
    4: ("a_p13_s4_base", "a_q2_s4_b"),
}
LO, HI = 39.13, 78.26
NH = 399
HUMAN = {"严格": (170, NH), "干净稿": (306, NH)}


def count(tags, scene, gate):
    k = n = 0
    for tag in tags:
        for f in sorted((POOL / tag).glob("s%dc*.md" % scene)):
            ft = BS.feat(f.read_text(encoding="utf-8-sig"))
            ln = 600 <= ft["len"] <= 900
            n += 1
            if gate == "干净稿":
                k += 1 if (ln and ft["C3"] == 0) else 0
            else:
                k += 1 if (ln and ft["C3"] == 0 and LO <= ft["O3c"] <= HI) else 0
    return k, n


def main() -> int:
    hl = {g: wilson(*HUMAN[g]) for g in HUMAN}
    print("人类：严格 %.2f%% [%.2f,%.2f] ／ 干净稿 %.2f%% [%.2f,%.2f]（n=%d）"
          % (100 * HUMAN["严格"][0] / NH, 100 * hl["严格"][0], 100 * hl["严格"][1],
             100 * HUMAN["干净稿"][0] / NH, 100 * hl["干净稿"][0], 100 * hl["干净稿"][1], NH))

    rows = []
    for g in ("严格", "干净稿"):
        print("\n=== %s ===" % g)
        print("格                n    机器率     95%%CI            人类下沿   余量")
        for s, (a, b) in PAIRS.items():
            for q, tags in (("旧", [a]), ("新", [b])):
                k, n = count(tags, s, g)
                lo, hi = wilson(k, n)
                margin = 100 * (hl[g][0] - hi)
                rows.append(dict(g=g, cell="s%d%s" % (s, q), k=k, n=n, rate=100 * k / n,
                                 lo=100 * lo, hi=100 * hi, margin=margin, human_lo=100 * hl[g][0]))
                print("s%d %s        %4d  %6.2f%%  [%6.2f,%6.2f]   %7.2f%%  %+6.2fpp"
                      % (s, q, n, 100 * k / n, 100 * lo, 100 * hi, 100 * hl[g][0], margin))
            k, n = count([a, b], s, g)
            lo, hi = wilson(k, n)
            margin = 100 * (hl[g][0] - hi)
            rows.append(dict(g=g, cell="s%d池" % s, k=k, n=n, rate=100 * k / n,
                             lo=100 * lo, hi=100 * hi, margin=margin, human_lo=100 * hl[g][0]))
            print("s%d 合并     %4d  %6.2f%%  [%6.2f,%6.2f]   %7.2f%%  %+6.2fpp"
                  % (s, n, 100 * k / n, 100 * lo, 100 * hi, 100 * hl[g][0], margin))

    strict_cells = [r for r in rows if r["g"] == "严格" and r["cell"].endswith(("旧", "新"))]
    clean_cells = [r for r in rows if r["g"] == "干净稿" and r["cell"].endswith(("旧", "新"))]
    j1 = all(r["hi"] < r["human_lo"] for r in strict_cells)
    j2 = any(r["hi"] >= r["human_lo"] for r in clean_cells)
    print("\nJ1（严格率 8 格全部上沿 < 人类下沿）：%s" % ("成立" if j1 else "**未成立**"))
    worst = min(strict_cells, key=lambda r: r["margin"])
    print("    最紧的格：%s 上沿 %.2f%% vs 人类下沿 %.2f%% ⇒ 余量 **%.2fpp** ⇒ %s"
          % (worst["cell"], worst["hi"], worst["human_lo"], worst["margin"],
             "≤10pp 判脆" if worst["margin"] <= 10 else "脆"))
    print("J2（干净稿出现重叠格 = 不逐格成立）：%s" % ("成立（有格重叠）" if j2 else "未成立（无格重叠）"))
    for r in clean_cells:
        flag = "  ← 与人类重叠" if r["hi"] >= r["human_lo"] else ""
        print("    %-5s 上沿 %6.2f vs 人类下沿 %6.2f 余量 %+6.2fpp%s"
              % (r["cell"], r["hi"], r["human_lo"], r["margin"], flag))
    print("\n注：逐格 8 次比较未做多重校正（判的是“是否全过”，校正只会更难通过）；人类锚的不确定性未传播。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
