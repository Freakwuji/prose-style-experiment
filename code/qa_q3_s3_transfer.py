# -*- coding: utf-8 -*-
"""`plans/471`：换题面（s3 第三题）检验最好配置是否成立（零额外调用）。"""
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
ARMS = [("新题 conn1g@2400", "a_q5_s3_cg24"), ("新题 state@1200", "a_q5_s3_c12")]
OLD = [("旧题 conn1g@2400（合并）", ["a_q4_s3_cg24", "a_q4_s3_cg24_rep"]),
       ("旧题 state@1200", ["a_q4_s3_c"])]


def stat(tags):
    rows = []
    for tag in ([tags] if isinstance(tags, str) else tags):
        d = ROOT / "results" / "pool_n19" / tag
        rows += [BS.feat(f.read_text(encoding="utf-8-sig")) for f in sorted(d.glob("s%dc*.md" % SC))]
    n = len(rows)
    lens = [r["len"] for r in rows]
    clean = [r for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return {"n": n, "med_len": st.median(lens), "sd_len": st.pstdev(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "long": sum(1 for r in rows if r["len"] > 900) / n,
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": len(clean) / n, "strict": len(strict) / n,
            "clean_share": (len(strict) / len(clean)) if clean else 0.0,
            "O3c_med": st.median([r["O3c"] for r in rows])}


def mde_prop(a, b, key):
    return 2.8 * math.sqrt(a[key] * (1 - a[key]) / a["n"] + b[key] * (1 - b[key]) / b["n"])


def main() -> int:
    res = {k: stat(t) for k, t in ARMS}
    old = {k: stat(t) for k, t in OLD}

    print("%-24s %4s %8s %7s %7s %8s %8s %8s %8s %9s" %
          ("臂", "n", "中位", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率", "内带率"))
    for k, _ in ARMS:
        r = res[k]
        print("%-24s %4d %8.1f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.1f%%" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], 100 * r["clean_share"]))
    print("\n（旧题参照，不作判据）")
    for k, _ in OLD:
        r = old[k]
        print("%-24s %4d %8.1f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%% %8.1f%%" %
              (k, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"], 100 * r["c3_flag"],
               100 * r["gate"], 100 * r["clean"], 100 * r["strict"], 100 * r["clean_share"]))

    a = res["新题 conn1g@2400"]
    b = res["新题 state@1200"]
    print("\n—— 新题上的配置差（conn1g@2400 − state@1200）——")
    for key, label in (("strict", "严格率"), ("clean", "干净稿"), ("gate", "长度门"), ("c3_flag", "C3")):
        d = a[key] - b[key]
        m = mde_prop(a, b, key)
        print("%-6s %5.1f%% vs %5.1f%%（Δ %+6.1fpp，MDE %5.1fpp，z %+.2f）"
              % (label, 100 * a[key], 100 * b[key], 100 * d, 100 * m, d / m if m else 0))
    dd = a["med_len"] - b["med_len"]
    print("中位 %6.1f vs %6.1f（Δ %+7.1f）" % (a["med_len"], b["med_len"], dd))

    print("\n—— 旧题上的同一配置差（参照）——")
    oa, ob = old["旧题 conn1g@2400（合并）"], old["旧题 state@1200"]
    print("严格率 %.1f%% vs %.1f%%（Δ %+.1fpp）" % (100 * oa["strict"], 100 * ob["strict"],
                                                 100 * (oa["strict"] - ob["strict"])))

    print("\n—— 判据 ——")
    d1 = a["strict"] - b["strict"]
    print("J1（新题配置差 ≥ 8pp）：%+.1fpp ⇒ %s" % (100 * d1, "成立" if d1 >= 0.08 else "**未成立**"))
    print("J2（新题 conn1g@2400 严格率 ≥ 35%%）：%.1f%% ⇒ %s"
          % (100 * a["strict"], "成立" if a["strict"] >= 0.35 else "**未成立**"))
    ok3 = 660 <= a["med_len"] <= 790 and a["c3_flag"] <= 0.36
    print("J3（中位 660–790 且 C3 ≤ 36%%）：%.1f / %.1f%% ⇒ %s"
          % (a["med_len"], 100 * a["c3_flag"], "成立" if ok3 else "**未成立**"))
    print("J4（偏短 ≤ 15%%）：%.1f%% ⇒ %s" % (100 * a["short"], "成立" if a["short"] <= 0.15 else "**未成立**"))
    print("J5（干净稿 ≥ 50%%）：%.1f%% ⇒ %s" % (100 * a["clean"], "成立" if a["clean"] >= 0.50 else "**未成立**"))
    print("J6（参照臂干净稿 ≥ 40%%）：%.1f%% ⇒ %s" % (100 * b["clean"], "成立" if b["clean"] >= 0.40 else "**未成立**"))

    (ROOT / "results" / "qa_q3_s3_transfer.json").write_text(
        json.dumps({"new": res, "old": old}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_q3_s3_transfer.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
