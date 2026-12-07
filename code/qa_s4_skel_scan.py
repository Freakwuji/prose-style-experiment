# -*- coding: utf-8 -*-
"""零成本扫描：s4 已有的骨架臂（`conn1g` / `conn1h`）能不能复现 s3 的配方效果。"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import band_twoside as BS      # noqa: E402

EDGE_LO, EDGE_HI = 39.13, 78.26
SC = 4
ARMS = [
    ("s4 题三 state@1200", "a_q3_s4_c"),
    ("s4 题三 state@2400", "a_q3_s4_2400"),
    ("s4 原题 conn1g@1200", "a_sk_conn1g_s4_1200"),
    ("s4 原题 conn1h@1200", "a_sk_conn1h_s4_1200"),
    ("s4 原题 conn1h@2400", "a_sk_conn1h_s4_2400"),
]


def stat(tag):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % SC))]
    if not rows:
        return None
    n = len(rows)
    lens = [r["len"] for r in rows]
    clean = [r for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return {"n": n, "med_len": st.median(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "long": sum(1 for r in rows if r["len"] > 900) / n,
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": len(clean) / n, "strict": len(strict) / n,
            "clean_share": (len(strict) / len(clean)) if clean else 0.0,
            "O3c_med": st.median([r["O3c"] for r in rows])}


def main() -> int:
    out = {}
    print("%-22s %4s %7s %7s %7s %8s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率", "内带率", "O3c中位"))
    for name, tag in ARMS:
        r = stat(tag)
        if r is None:
            print("%-22s （无数据 %s）" % (name, tag))
            continue
        out[name] = r
        print("%-22s %4d %7.1f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.2f" %
              (name, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"],
               100 * r["c3_flag"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"],
               100 * r["clean_share"], r["O3c_med"]))

    print("\n—— 判读（配方骨架能不能搬到 s4）——")
    g = out.get("s4 原题 conn1g@1200")
    if g:
        print("conn1g@1200 on s4：中位 %.1f、干净稿 %.1f%%、严格率 %.1f%%、C3 %.1f%%"
              % (g["med_len"], 100 * g["clean"], 100 * g["strict"], 100 * g["c3_flag"]))
        print("对照 s3：conn1g@3600 干净稿 45.8%%、严格率 35.0%%、C3 40.0%%（Q3）；"
              "conn1g@2400 干净稿 44.2%%、严格率 29.2%%（Q2）")
        print("⇒ 若 s4 的干净稿/严格率与 s3 同量级 ⇒ 配方骨架可跨场景；若明显更低 ⇒ 场景有代价")

    (ROOT / "results" / "qa_s4_skel_scan.json").write_text(
        json.dumps({"arms": out}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_s4_skel_scan.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
