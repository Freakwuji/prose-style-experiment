# -*- coding: utf-8 -*-
"""v2 可引用清单（`plans/371`）的数字复算：每一条都现场重算并 PASS/FAIL。零调用。

口径（写死）：
  门 = 600 ≤ len ≤ 900
  干净 = 门 ∧ C3==0
  严格 = 干净 ∧ 39.13 ≤ O3c ≤ 78.26       （= band_twoside [0.7H,1.4H]，H.O3c=55.9）
  人类侧读 results/qa_human_strict.json（n=399）
用法：python -X utf8 code/qa_v2_verify.py   —— 全 PASS 退出 0，否则退出 1
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

E = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
LO, HI = 39.13, 78.26


def gates(rows, F):
    gate = clean = strict = 0
    for r in rows:
        d = dict(zip(F, r))
        g = 600 <= d["len"] <= 900
        c = g and d["C3"] == 0
        s = c and LO <= d["O3c"] <= HI
        gate += g
        clean += c
        strict += s
    n = len(rows)
    return (100.0 * gate / n, 100.0 * clean / n, 100.0 * strict / n, n) if n else (0, 0, 0, 0)


def main() -> int:
    j = json.loads((ROOT / "results" / "qa_arm_features.json").read_text(encoding="utf-8"))
    F, A = j["fields"], j["arms"]

    grp = {}
    for t, v in A.items():
        m = v["meta"]
        sc, fl = m.get("scene_file"), m.get("fill")
        if isinstance(sc, int) and isinstance(fl, str):
            grp.setdefault((sc, fl), []).extend(v["rows"])

    arm = {t: gates(v["rows"], F) for t, v in A.items()}
    grp_r = {k: gates(rr, F) for k, rr in grp.items()}

    checks = []

    def chk(name, got, want, tol=0.06):
        ok = abs(got - want) <= tol
        checks.append(ok)
        print("%-46s 实得 %7.2f  期望 %7.2f  %s" % (name, got, want, "PASS" if ok else "FAIL"))

    def chkn(name, got, want):
        ok = got == want
        checks.append(ok)
        print("%-46s 实得 %7d  期望 %7d  %s" % (name, got, want, "PASS" if ok else "FAIL"))

    chk("场景3 E 合并 严格%", grp_r[(3, E)][2], 22.6)
    chkn("场景3 E 合并 n", grp_r[(3, E)][3], 558)
    chk("场景2 E 合并 严格%", grp_r[(2, E)][2], 11.7)
    chk("场景1 E 合并 严格%", grp_r[(1, E)][2], 8.3)
    chk("场景4 E 合并 严格%", grp_r[(4, E)][2], 10.3)
    chk("场景3 E 去dense 严格%",
        [v for k, v in grp_r.items() if k[0] == 3 and k[1] == E.replace("dense,", "")][0][2], 19.2)
    d4 = [v for k, v in grp_r.items() if k[0] == 4 and k[1].endswith("dense4")][0]
    chk("场景4 E+dense4 单配 严格%", d4[2], 23.3)

    solid = {k: v for k, v in arm.items() if v[3] >= 60}   # 只用 n>=60，避开小样本最大值陷阱
    best = max(solid.items(), key=lambda x: x[1][2])
    print("\n单臂最高严格：%s  n=%d  %.1f%%" % (best[0], best[1][3], best[1][2]))
    chk("单臂最高严格%（a_p27_s3_null）", arm["a_p27_s3_null"][2], 26.5)
    bg = max(solid.items(), key=lambda x: x[1][0])
    print("单臂最高长度门：%s  n=%d  %.1f%%（plans/348 记 73.3%%，n=60）"
          % (bg[0], bg[1][3], bg[1][0]))
    chk("单臂最高长度门%（n>=60）", bg[1][0], 73.3)

    hp = ROOT / "results" / "qa_human_strict.json"
    hj = json.loads(hp.read_text(encoding="utf-8"))
    rows = hj["rows"]
    n = len(rows)
    clean = sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0)
    strict = sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0 and LO <= r["O3c"] <= HI)
    print("\n人类 n=%d" % n)
    chk("人类 干净稿%", 100.0 * clean / n, 76.7)
    chk("人类 严格%", 100.0 * strict / n, 42.6)

    print("\n%s（%d 项检查）" % ("全部 PASS" if all(checks) else "存在 FAIL", len(checks)))
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
