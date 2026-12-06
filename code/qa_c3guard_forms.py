# -*- coding: utf-8 -*-
"""`plans/469`：`C3` 守卫两种形式（禁令式 vs 计数式）在最好那格上的效果（零额外调用）。"""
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
SC = 3
ARMS = [("基线 conn1g@2400（两批合并）", None),
        ("禁令式守卫", "a_q4_s3_cg24_c3"),
        ("计数式守卫", "a_q4_s3_cg24_c3n")]
BASE_TAGS = ["a_q4_s3_cg24", "a_q4_s3_cg24_rep"]


def stat(tag):
    d = ROOT / "results" / "pool_n19" / tag
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % SC))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    return {"n": n, "med_len": st.median(lens), "sd_len": st.pstdev(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "long": sum(1 for r in rows if r["len"] > 900) / n,
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "c3_sum": sum(r["C3"] for r in rows) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0) / n,
            "strict": sum(1 for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0
                          and EDGE_LO <= r["O3c"] <= EDGE_HI) / n,
            "O3c_med": st.median([r["O3c"] for r in rows])}


def pooled_base():
    parts = [stat(t) for t in BASE_TAGS]
    n = sum(p["n"] for p in parts)
    out = {"n": n}
    for k in ("short", "long", "c3_flag", "c3_sum", "gate", "clean", "strict"):
        out[k] = sum(p[k] * p["n"] for p in parts) / n
    out["med_len"] = sum(p["med_len"] for p in parts) / len(parts)
    out["sd_len"] = parts[-1]["sd_len"]
    out["O3c_med"] = sum(p["O3c_med"] for p in parts) / len(parts)
    return out


def mde_prop(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def main() -> int:
    res = {"基线 conn1g@2400（两批合并）": pooled_base()}
    for k, t in ARMS[1:]:
        res[k] = stat(t)

    print("%-24s %4s %8s %7s %7s %8s %8s %8s %8s %8s" %
          ("臂", "n", "中位", "偏短", "偏长", "C3命中", "C3均值", "长度门", "干净稿", "严格率"))
    for k, _ in ARMS:
        r = res[k]
        print("%-24s %4d %8.1f %6.1f%% %6.1f%% %7.1f%% %8.2f %7.1f%% %7.1f%% %7.1f%%" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               r["c3_sum"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"]))

    base = res["基线 conn1g@2400（两批合并）"]
    print("\n—— 相对基线 ——")
    for k in ("禁令式守卫", "计数式守卫"):
        b = res[k]
        for key, label in (("c3_flag", "C3"), ("clean", "干净稿"), ("strict", "严格率"),
                           ("gate", "长度门"), ("short", "偏短"), ("long", "偏长")):
            dd = b[key] - base[key]
            mm = mde_prop(base, b, key)
            print("%-10s %-6s %5.1f%% → %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
                  % (k, label, 100 * base[key], 100 * b[key], 100 * dd, 100 * mm, dd / mm if mm else 0))
        print()

    a, b = res["禁令式守卫"], res["计数式守卫"]
    print("\n—— 判据 ——")
    print("J1（禁令式 C3 ≤ 20%%）：%.1f%% ⇒ %s" % (100 * a["c3_flag"], "成立" if a["c3_flag"] <= 0.20 else "**未能证明**"))
    print("J2（计数式 C3 ≤ 20%%）：%.1f%% ⇒ %s" % (100 * b["c3_flag"], "成立" if b["c3_flag"] <= 0.20 else "**未能证明**"))
    d = b["c3_flag"] - a["c3_flag"]
    print("J3（两臂 C3 差 ≥ 8pp）：%.1fpp ⇒ %s" % (100 * d, "成立" if abs(d) >= 0.08 else "**未能分出**"))
    ok4 = all(660 <= res[k]["med_len"] <= 760 for k in ("禁令式守卫", "计数式守卫"))
    print("J4（两臂中位都在 660–760）：%.1f / %.1f ⇒ %s"
          % (a["med_len"], b["med_len"], "成立" if ok4 else "**未成立**"))
    print("J5（两臂干净稿 ≥ 62%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * a["clean"], 100 * b["clean"], "成立" if min(a["clean"], b["clean"]) >= 0.62 else "**未能证明**"))
    print("J6（两臂严格率 ≥ 50%%）：%.1f%% / %.1f%% ⇒ %s"
          % (100 * a["strict"], 100 * b["strict"], "成立" if min(a["strict"], b["strict"]) >= 0.50 else "**未能证明**"))

    (ROOT / "results" / "qa_c3guard_forms.json").write_text(
        json.dumps({"arms": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_c3guard_forms.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
