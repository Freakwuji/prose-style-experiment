# -*- coding: utf-8 -*-
"""零成本 B 线外部效度对照：人类 399 份 vs 我们最好的生成臂，按同一口径拆成
`干净稿` / `干净稿内带率` / `C3` / `中位`，看两边**失败模式**是否同一件事。
"""
from __future__ import annotations

import json
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

EDGE_LO, EDGE_HI = 39.13, 78.26
OURS = [("s3 Q2 conn1g@2400（最好）", 3, "a_q4_s3_cg24"),
        ("s3 Q3 conn1g@3600", 3, "a_q5_s3_cg36"),
        ("s4 Q3 conn1g@3600", 4, "a_q5_s4_cg36"),
        ("s1 conn1h@3600", 1, "a_sk_conn1h_s1_3600"),
        ("s3 Q5 conn1g@4800", 3, "a_q5_s3_cg48_q5")]


def ours(sc, tag):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % sc))]
    return rows


def rates(rows):
    n = len(rows)
    lens = [r["len"] for r in rows]
    clean = [r for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return {"n": n, "med": st.median(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "c3": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": len(clean) / n, "strict": len(strict) / n,
            "inner": (len(strict) / len(clean)) if clean else float("nan")}


def main() -> int:
    h = json.loads((ROOT / "results" / "qa_human_strict.json").read_text(encoding="utf-8"))
    hr = h["rows"]
    if isinstance(hr[0], dict):
        rows = [{"len": r["len"], "C3": r["C3"], "O3c": r["O3c"]} for r in hr]
    else:
        rows = hr
    H = rates(rows)

    print("%-26s %4s %7s %7s %7s %7s %7s %7s %7s" %
          ("", "n", "中位", "偏短", "C3命中", "长度门", "干净稿", "严格率", "干净稿内带率"))
    print("%-26s %4d %7.1f %6.1f%% %7.1f%% %6.1f%% %7.1f%% %7.1f%% %8.1f%%" %
          ("人类（三位作者，399 份）", H["n"], H["med"], 100 * H["short"], 100 * H["c3"],
           100 * H["gate"], 100 * H["clean"], 100 * H["strict"], 100 * H["inner"]))
    O = {}
    for name, sc, tag in OURS:
        r = rates(ours(sc, tag))
        O[name] = r
        print("%-26s %4d %7.1f %6.1f%% %7.1f%% %6.1f%% %7.1f%% %7.1f%% %8.1f%%" %
              (name, r["n"], r["med"], 100 * r["short"], 100 * r["c3"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], 100 * r["inner"]))

    print("\n—— 两个失败模式的分解 ——")
    best = O["s3 Q2 conn1g@2400（最好）"]
    print("严格率：人类 %.1f%% / 我们最好 %.1f%%（差 %+.1fpp）"
          % (100 * H["strict"], 100 * best["strict"], 100 * (best["strict"] - H["strict"])))
    print("干净稿：人类 %.1f%% / 我们最好 %.1f%%（差 %+.1fpp）← **最大缺口**"
          % (100 * H["clean"], 100 * best["clean"], 100 * (best["clean"] - H["clean"])))
    print("干净稿内带率：人类 %.1f%% / 我们最好 %.1f%%（差 %+.1fpp）← **我们反而更高**"
          % (100 * H["inner"], 100 * best["inner"], 100 * (best["inner"] - H["inner"])))
    print("C3 命中率：人类 %.1f%% / 我们最好 %.1f%%（差 %+.1fpp）← **干净稿缺口的来源**"
          % (100 * H["c3"], 100 * best["c3"], 100 * (best["c3"] - H["c3"])))
    print("长度门：人类 %.1f%% / 我们最好 %.1f%%（差 %+.1fpp）"
          % (100 * H["gate"], 100 * best["gate"], 100 * (best["gate"] - H["gate"])))

    print("\n—— 若把 C3 拉到人类水平，我们能到多少（**纯算术推演，不是实验**）——")
    for name, r in O.items():
        hypo_gate = r["gate"]
        hypo_clean = hypo_gate * (1 - H["c3"])
        hypo_strict = hypo_clean * H["inner"]
        print("%-26s 干净稿 %.1f%% → %.1f%%、严格率 %.1f%% → %.1f%%"
              % (name, 100 * r["clean"], 100 * hypo_clean, 100 * r["strict"], 100 * hypo_strict))

    out = {"human": H, "ours": O}
    (ROOT / "results" / "qa_external_validity.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_external_validity.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
