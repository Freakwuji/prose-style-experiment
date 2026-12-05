# -*- coding: utf-8 -*-
"""qa_arms —— 多臂紧凑对比表（同窗批次的读数面板）。

为什么单独写：`qa_compare.py` 只做**两臂**、且只给六轴；
而同窗批次常要一次看 3–4 个臂，并且**必须同时报**：
  · 长度门（600–900 双边界）**以及** `>900` 上界比例（`plans/274` V4 要求）；
  · 段数中位 / 段均字数中位（`plans/271` 诊断出的长度机制）；
  · 六轴中位。
本脚本只读 `results/pool_n19/<tag>/s?c??.md`，**不调用任何 API**，不写盘。

用法：
  python -X utf8 code/qa_arms.py --tag a_p15_s1_base --tag a_p15_s1_null --tag a_p15_s1_nodense
  python -X utf8 code/qa_arms.py --tag a_p14b_base --tag a_p14b_nodense --scene 4 --json qa_p15_panel
"""
from __future__ import annotations

import argparse
import json
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_metrics as Q  # noqa: E402

CJK = re.compile(r"[\u4e00-\u9fff]")
AXES = ("O3c", "O3", "S1", "C2", "C3", "C", "Bc", "ci")


def hz(s: str) -> int:
    return len(CJK.findall(s))


def panel(tag: str) -> dict:
    raw = Q.load(tag)
    if not raw:
        return {"n": 0}
    lens = [r["len"] for r in raw]
    d = Q.BASE / tag
    paras, parlens = [], []
    for f in sorted(d.glob("s?c??.md")):
        if ".skel" in f.name or ".meta" in f.name:
            continue
        ps = [p for p in f.read_text(encoding="utf-8-sig").split("\n") if p.strip()]
        paras.append(len(ps))
        if ps:
            parlens.append(st.mean(hz(p) for p in ps))
    n = len(lens)
    out = {
        "n": n,
        "len_med": st.median(lens),
        "len_q1": sorted(lens)[n // 4],
        "len_q3": sorted(lens)[3 * n // 4],
        "gate": round(100.0 * sum(1 for x in lens if 600 <= x <= 900) / n, 1),
        "under600": round(100.0 * sum(1 for x in lens if x < 600) / n, 1),
        "over900": round(100.0 * sum(1 for x in lens if x > 900) / n, 1),
        "clean": round(100.0 * sum(1 for r in raw if Q.len_ok(r) and r["C3"] == 0) / n, 1),
        "para_med": round(st.median(paras), 1) if paras else 0.0,
        "para_len": round(st.median(parlens), 1) if parlens else 0.0,
    }
    for a in AXES:
        out[a] = round(st.median([r[a] for r in raw]), 2)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", action="append", required=True)
    ap.add_argument("--scene", default=None, help="仅用于标题显示，不改筛选口径（按 tag 目录全取）")
    ap.add_argument("--json", default=None, help="写 results/<name>.json")
    a = ap.parse_args()

    rows = {t: panel(t) for t in a.tag}
    head = ("tag", "n", "长度门", "<600", ">900", "干净稿", "字中位", "段数", "段均",
            "O3c", "O3", "S1", "C", "C3", "ci")
    print("场景 %s  |  n  |  长度门(600-900)  |  <600  |  >900  |  干净稿  |  汉字中位[Q1,Q3]  |  段数  |  段均  |  O3c  |  O3  |  S1  |  C  |  C3  |  ci"
          % (a.scene or "全部"))
    print("-" * 150)
    for t, r in rows.items():
        if not r.get("n"):
            print("%-26s  (无稿)" % t)
            continue
        print("%-26s %3d  %6.1f%%  %6.1f%%  %5.1f%%  %6.1f%%  %4d[%3d,%3d]  %4.1f  %5.1f  %5.2f %6.2f %5.2f %5.2f %5.2f %6.2f"
              % (t, r["n"], r["gate"], r["under600"], r["over900"], r["clean"],
                 r["len_med"], r["len_q1"], r["len_q3"], r["para_med"], r["para_len"],
                 r["O3c"], r["O3"], r["S1"], r["C"], r["C3"], r["ci"]))
    if a.json:
        p = ROOT / "results" / (a.json if a.json.endswith(".json") else a.json + ".json")
        p.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8", newline="")
        print("→ %s" % p.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
