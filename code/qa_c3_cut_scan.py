# -*- coding: utf-8 -*-
"""零成本：找出 s4「原题 @1200」的那一臂，并算 `state → conn1g` 的 `C3` 削减量，
用来判 A61 里"s3 削 23pp、s4 只削 11pp"到底是**场景**差异还是**题面**差异。"""
from __future__ import annotations

import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

SC = 4
WANT = (550.0, 560.0)          # 445 记的原题 1200 中位 554.5


def stat(d):
    files = sorted(d.glob("s%dc*.md" % SC))
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    if not rows:
        return None
    return {"n": len(rows), "med": st.median([r["len"] for r in rows]),
            "c3": sum(1 for r in rows if r["C3"] != 0) / len(rows),
            "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / len(rows)}


def main() -> int:
    base = ROOT / "results" / "pool_n19"
    hits = []
    for d in sorted(base.iterdir()):
        if not d.is_dir() or "s4" not in d.name:
            continue
        r = stat(d)
        if r and WANT[0] <= r["med"] <= WANT[1]:
            hits.append((d.name, r))
    print("—— s4 里中位落在 550–560 的臂（找 445 记的「原题 1200」）——")
    for name, r in hits:
        print("%-22s n=%3d 中位 %6.1f  C3 %5.1f%%  干净稿 %5.1f%%"
              % (name, r["n"], r["med"], 100 * r["c3"], 100 * r["clean"]))
    if not hits:
        print("（没找到，改用最近邻）")

    print("\n—— `C3` 削减量对照（同场景内）——")
    pairs = [("s4 原题", "a_p13_s4_base", "a_sk_conn1g_s4_1200"),
             ("s4 题三", "a_q3_s4_c", "a_q5_s4_cg24")]
    for label, a, b in pairs:
        ra = stat(base / a) if (base / a).exists() else None
        rb = stat(base / b) if (base / b).exists() else None
        if ra and rb:
            print("%-8s state 中位 %6.1f C3 %5.1f%% → conn1g 中位 %6.1f C3 %5.1f%%  ⇒ 削减 %+5.1fpp"
                  % (label, ra["med"], 100 * ra["c3"], rb["med"], 100 * rb["c3"],
                     100 * (rb["c3"] - ra["c3"])))
    print("\n参考（s3）：题三 state@1200 C3 45.8% → conn1g@3600 C3 40.0% ⇒ 削减 −5.8pp；"
          "Q2 state@1200 C3 25.8% → conn1g@2400 31.7% ⇒ +5.9pp")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
