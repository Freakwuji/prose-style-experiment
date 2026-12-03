# -*- coding: utf-8 -*-
"""带内选择：从若干轮的稿子里挑出「落进人锚带」的稿子，并给出按场景的分层画像。

背景（plans/124、125）：Bc 与 ci 不是权衡线，机器稿两头都不稳，调提示词调不进带；
按带筛选能把两个轴同时拉进人锚区间。带默认取
    Bc ≤ 3.0  且  ci ∈ [45, 75]   （人锚 Bc 1.99、ci 58.3）

  python -X utf8 code/band_select.py --tags r51,bc_sent51 --out band51
  python -X utf8 code/band_select.py --tags r51,bc_sent51 --bc 2.5 --lo 50 --hi 70 --json

输出：results/band_pool/<out>/ 下的选中稿（文件名带来源轮次），以及 results/band_scores.json。
只读源文件，不改任何已有语料。
"""
from __future__ import annotations

import argparse
import json
import shutil
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import cohesion as K            # noqa: E402
import cue_detect as C          # noqa: E402
import defect_axes as D         # noqa: E402
from check_rounds import ci_rate, head_o3c   # noqa: E402
from build_pool_specs import human_anchors   # noqa: E402

HUMAN = {"O3c": 55.9, "O3c_all": 52.6, "O3": 636.2, "S1": 40.0, "C3": 0.0,
         "C2": 128.1, "C": 1.39, "Bc": 1.99, "ci": 58.3, "C3pos": 25.0}


def feats(t: str) -> dict:
    g = lambda k: float(((C.score(t) or {}).get(k) or {}).get("rate", 0) or 0)  # noqa: E731
    return {"O3c": head_o3c(t) or (K.char_overlap(t)["O3c"]),
            "O3c_all": K.char_overlap(t)["O3c"], "O3": K.rates(t)["O3"],
            "S1": K.rates(t)["S1"], "C3": g("C3"), "C2": g("C2"), "C6": g("C6"),
            "C": D.rates(t)["C"], "Bc": D.rates(t)["Bc"], "ci": ci_rate(t)}


def scan(tags: list[str]) -> list[dict]:
    rows = []
    for tag in tags:
        for p in sorted((ROOT / "results" / "pool_n19" / tag).glob("s*c*.md")):
            t = p.read_text(encoding="utf-8-sig")
            rows.append({"tag": tag, "name": p.name, "scene": p.name[1], "text": t,
                         "f": feats(t)})
    return rows


def profile(rows: list[dict]) -> dict:
    if not rows:
        return {}
    keys = ("O3c", "O3c_all", "O3", "S1", "C2", "C", "Bc", "ci")
    out = {k: round(st.median([r["f"][k] for r in rows]), 1) for k in keys}
    out["C6"] = round(st.median([r["f"]["C6"] for r in rows]), 1)
    out["C3pos"] = round(100.0 * sum(1 for r in rows if r["f"]["C3"] > 0) / len(rows), 1)
    out["n"] = len(rows)
    return out


def line(label: str, m: dict) -> str:
    if not m:
        return "%-22s 0 份" % label
    return ("%-22s n=%3d  O3c %5.1f  O3 %5.0f  S1 %4.1f  C2 %5.0f  C %4.2f  Bc %4.2f  ci %5.1f  C3阳性 %3.0f%%"
            % (label, m["n"], m["O3c"], m["O3"], m["S1"], m["C2"], m["C"], m["Bc"], m["ci"], m["C3pos"]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", required=True, help="逗号分隔的轮次目录名")
    ap.add_argument("--out", default="band", help="results/band_pool/<out>/")
    ap.add_argument("--bc", type=float, default=3.0, help="Bc 上限（人锚 1.99）")
    ap.add_argument("--lo", type=float, default=45.0, help="ci 下限（人锚 58.3）")
    ap.add_argument("--hi", type=float, default=75.0, help="ci 上限")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    tags = [t.strip() for t in a.tags.split(",") if t.strip()]
    allrows = scan(tags)
    keep = [r for r in allrows if r["f"]["Bc"] <= a.bc and a.lo <= r["f"]["ci"] <= a.hi]
    print("合池 %d 份（%s）｜ 带：Bc≤%.2f、ci∈[%.0f,%.0f] ｜ 命中 %d 份（%.0f%%）"
          % (len(allrows), ",".join(tags), a.bc, a.lo, a.hi, len(keep),
             100.0 * len(keep) / max(len(allrows), 1)))
    print(line("人锚", {"n": 40, "O3c": HUMAN["O3c"], "O3": HUMAN["O3"], "S1": HUMAN["S1"],
                        "C2": HUMAN["C2"], "C": HUMAN["C"], "Bc": HUMAN["Bc"],
                        "ci": HUMAN["ci"], "C3pos": HUMAN["C3pos"]}))
    print(line("全部（未筛）", profile(allrows)))
    print(line("带内", profile(keep)))
    for sc in "12345":
        sub = [r for r in keep if r["scene"] == sc]
        print(line("  场景 %s" % sc, profile(sub)))

    od = ROOT / "results" / "band_pool" / a.out
    od.mkdir(parents=True, exist_ok=True)
    for old in od.glob("*.md"):
        old.unlink()
    for r in keep:
        (od / ("%s__%s" % (r["tag"], r["name"]))).write_text(r["text"], encoding="utf-8")
    out = {"tags": tags, "band": {"bc_max": a.bc, "ci": [a.lo, a.hi]},
           "pool_n": len(allrows), "picked": len(keep),
           "yield": round(len(keep) / max(len(allrows), 1), 3),
           "profile_pool": profile(allrows), "profile_band": profile(keep),
           "by_scene": {sc: profile([r for r in keep if r["scene"] == sc]) for sc in "12345"},
           "items": [{"tag": r["tag"], "file": r["name"], **{k: round(v, 2) for k, v in r["f"].items()}}
                     for r in keep]}
    (ROOT / "results" / "band_scores.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ results/band_pool/%s/（%d 份）｜ results/band_scores.json" % (a.out, len(keep)))
    if a.json:
        print(json.dumps(out["profile_band"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
