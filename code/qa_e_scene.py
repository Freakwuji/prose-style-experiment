# -*- coding: utf-8 -*-
"""零成本复用：用**已有**的 s1 剂量阶梯测 `e(s1, conn1h)`，检验 `A48`（弹性是骨架属性）能否跨场景成立。

已有臂（`results/pool_n19/`，各 n=120，同题面同骨架、只差剂量）：
  a_sk_conn1h_s1_2400 / a_sk_conn1h_s1_3600   → s1，conn1h
参考（s3，conn1g）：2400 / 3600 / 4800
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

LADDERS = [
    ("s1 conn1h", 1, [(2400, "a_sk_conn1h_s1_2400"), (3600, "a_sk_conn1h_s1_3600"),
                      (4800, "a_sk_conn1h_s1_4800")]),
    ("s3 conn1g", 3, [(2400, "a_q5_s3_cg24"), (3600, "a_q5_s3_cg36"), (4800, "a_q5_s3_cg48")]),
]


def stat(tag, sc):
    d = ROOT / "results" / "pool_n19" / tag
    files = sorted(d.glob("s%dc*.md" % sc))
    rows = [BS.feat(f.read_text(encoding="utf-8-sig")) for f in files]
    if not rows:
        return None
    n = len(rows)
    lens = [r["len"] for r in rows]
    clean = [r for r in rows if 600 <= r["len"] <= 900 and r["C3"] == 0]
    strict = [r for r in clean if EDGE_LO <= r["O3c"] <= EDGE_HI]
    return {"n": n, "med_len": st.median(lens), "sd_len": st.pstdev(lens),
            "short": sum(1 for r in rows if r["len"] < 600) / n,
            "long": sum(1 for r in rows if r["len"] > 900) / n,
            "c3_flag": sum(1 for r in rows if r["C3"] != 0) / n,
            "gate": sum(1 for r in rows if 600 <= r["len"] <= 900) / n,
            "clean": len(clean) / n, "strict": len(strict) / n}


def main() -> int:
    out = {}
    print("%-12s %6s %4s %8s %7s %7s %8s %8s %8s %8s" %
          ("阶梯", "剂量", "n", "中位", "偏短", "偏长", "C3命中", "长度门", "干净稿", "严格率"))
    for name, sc, cells in LADDERS:
        out[name] = []
        for dose, tag in cells:
            r = stat(tag, sc)
            if r is None:
                print("%-12s %6d  （无数据 %s）" % (name, dose, tag))
                continue
            out[name].append({"dose": dose, "tag": tag, **r})
            print("%-12s %6d %4d %8.1f %6.1f%% %6.1f%% %7.1f%% %7.1f%% %7.1f%% %7.1f%%" %
                  (name, dose, r["n"], r["med_len"], 100 * r["short"], 100 * r["long"],
                   100 * r["c3_flag"], 100 * r["gate"], 100 * r["clean"], 100 * r["strict"]))

    print("\n—— 相邻两档的弹性 e = ln(中位比) / ln(剂量比) ——")
    es = {}
    for name, sc, cells in LADDERS:
        rows = out.get(name) or []
        for a, b in zip(rows, rows[1:]):
            e = math.log(b["med_len"] / a["med_len"]) / math.log(b["dose"] / a["dose"])
            es[(name, a["dose"], b["dose"])] = e
            print("%-12s %5d→%-5d e = %+.4f  （中位 %.1f → %.1f）"
                  % (name, a["dose"], b["dose"], e, a["med_len"], b["med_len"]))

    s1 = [e for (name, _, _), e in es.items() if name.startswith("s1")]
    s3 = [e for (name, _, _), e in es.items() if name.startswith("s3")]
    print("\n—— 判据（`A48`：弹性是骨架属性，应跨场景同量级）——")
    if s1:
        print("s1 的 e = %s" % ", ".join("%+.4f" % e for e in s1))
        print("s3 的 e = %s" % ", ".join("%+.4f" % e for e in s3))
        ok = all(0.10 <= e <= 0.25 for e in s1)
        print("J1（s1 的 e 落在 0.10–0.25，与 s3 同量级）：%s ⇒ %s"
              % ("是" if ok else "否", "成立" if ok else "**未成立（弹性可能是场景属性）**"))

    (ROOT / "results" / "qa_e_scene.json").write_text(
        json.dumps({"ladders": out, "e": {"%s %d→%d" % k: v for k, v in es.items()}},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/qa_e_scene.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
