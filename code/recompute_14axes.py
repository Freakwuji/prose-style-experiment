# -*- coding: utf-8 -*-
"""「14 轴时代」复算表：把候选轴 v3.15-d（顶针 > 4.0）叠上去，看现有结论怎么变。

**不改判据、不改 gate.json、不改 gate_axes.ALL_AXES**——本脚本只在内存里多算一根轴，
回答一个问题：如果登记成 14 根，R101/R102/R103/真人锚点各是什么状态？

为什么要做：`plans/61` §6.3 说「R101 的 13/13 要改称 13 轴时代的结论」，
但那是一句话，不是一张能核对的表。这张表把根数、轴名、出带项列全，供登记后直接替换。

用法：python -X utf8 code/recompute_14axes.py [--thr 4.0] [--json results/recompute_14axes.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gate_axes as G                    # noqa: E402  唯一口径
from probe_defects import rate_of_text   # noqa: E402

GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
BAND = "L"          # gate.json 里带的键就是 "L"（其 author/role 字段写明是目标作者刘慈欣）

CASES = [
    ("R101-s1", "results/samples_r97/s1n12.md", "曾宣布 13/13"),
    ("R101-s2", "results/samples_r97/s2n12.md", "曾宣布 13/13"),
    ("R102-s1", "results/samples_r102/s1n13.md", "只给规则盲写"),
    ("R102-s2", "results/samples_r102/s2n13.md", "只给规则盲写"),
    ("R102-s1b", "results/samples_r102/s1n13b.md", "只给规则盲写"),
    ("R103-s1", "results/samples_r103/s1n14.md", "规则+体例"),
    ("R103-s2", "results/samples_r103/s2n14.md", "规则+体例"),
    ("R103-s1b", "results/samples_r103/s1n14b.md", "规则+体例（最好的一份）"),
    ("真人-s1", "evals/blind/r6/src/s1.txt", "人类锚点"),
    ("真人-s2", "evals/blind/r6/src/s2.txt", "人类锚点"),
    ("真人-s3", "evals/blind/r6/src/s3.txt", "人类锚点（h7）"),
    ("真人-s4", "evals/blind/r6/src/s4.txt", "人类锚点（h7）"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--thr", type=float, default=4.0, help="候选轴阈值（plans/61 §3 建议 4.0）")
    ap.add_argument("--band", default="L", choices=["L", "H"],
                    help="对照哪条带：L=像不像刘慈欣；H=像不像人写的（§V3.1 两带不得混用）")
    ap.add_argument("--json", default="results/recompute_14axes.json")
    a = ap.parse_args()
    global BAND
    BAND = a.band

    stats = GATE["bands"][BAND]["stats"]
    rows = []
    for name, rel, note in CASES:
        f = ROOT / rel
        if not f.exists():
            print("!! 缺文件 %s（%s），跳过" % (rel, name))
            continue
        t = f.read_text(encoding="utf-8", errors="replace")
        ax = G.axes(t)
        if not ax:
            print("!! %s 太短，无法打分" % name)
            continue
        out13 = [k for k in G.ALL_AXES
                 if not (stats[k]["p10"] <= ax[k] <= stats[k]["p90"])]
        anad = rate_of_text(t)
        anad_reject = anad > a.thr
        out14 = out13 + (["anad_per1k"] if anad_reject else [])
        rows.append({
            "name": name, "note": note, "n_cjk": sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff"),
            "in13": len(G.ALL_AXES) - len(out13), "total13": len(G.ALL_AXES),
            "out13": out13, "anad": round(anad, 2), "anad_reject": anad_reject,
            "in14": len(G.ALL_AXES) + 1 - len(out14), "total14": len(G.ALL_AXES) + 1,
        })

    print("候选轴：anad_per1k > %.1f 判拒（plans/61 §3）\n" % a.thr)
    print("%-10s %6s %8s %8s %8s %s" % ("样本", "汉字", "13轴在带", "顶针/千", "14轴在带", "备注"))
    for r in rows:
        flag = "  ← 被新轴判掉" if r["anad_reject"] and not r["out13"] else ""
        print("%-10s %6d %5d/%-2d %8.2f %5d/%-2d %s%s" % (
            r["name"], r["n_cjk"], r["in13"], r["total13"], r["anad"],
            r["in14"], r["total14"], r["note"], flag))

    print("\n出带明细（13 轴）：")
    for r in rows:
        if r["out13"]:
            print("  %-10s %s" % (r["name"], "、".join(r["out13"])))

    print("\n复盘：")
    n13 = [r["name"] for r in rows if r["in13"] == r["total13"]]
    n14 = [r["name"] for r in rows if r["in14"] == r["total14"]]
    print("  13/13 全在带：%s" % (("、".join(n13)) if n13 else "无"))
    print("  14/14 全在带：%s" % (("、".join(n14)) if n14 else "无"))
    print("  被新轴从「满分」拉下来的：%s" % (
        "、".join(r["name"] for r in rows if r["in13"] == r["total13"] and r["anad_reject"]) or "无"))
    print("  真人锚点有没有被误杀：%s" % (
        "、".join(r["name"] for r in rows if r["note"].startswith("人类") and r["anad_reject"]) or "没有"))

    (ROOT / a.json).write_text(json.dumps(
        {"threshold": a.thr, "band": BAND, "rows": rows}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print("\n→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
