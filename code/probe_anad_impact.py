# -*- coding: utf-8 -*-
"""把候选轴 v3.15-d（顶针 > 3.0/千字 即拒）套到**全部历史样本**上，看影响面。

改判据会翻转旧结论，所以登记前必须先回答：到底有几份会被这根轴判掉？
本脚本只读、只统计，不改任何样本或结论文件。

三张表：
  1. 按目录统计：每个 `results/samples_*` 目录里有多少份超阈；
  2. 逐个超阈文件：值、目录、文件名（便于回查那些「已宣布在带内」的结论）；
  3. 总体：超阈份数 / 总份数（这是加轴后的历史翻转率）。

口径与 `plans/61` 一致：`probe_defects.rate_of_text`（span=2、跨句均计），阈值 3.0。

用法：python -X utf8 code/probe_anad_impact.py [--json results/anad_impact.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from probe_defects import rate_of_text      # noqa: E402  单一口径，别另写一遍

THR = 3.0
MIN_CJK = 300     # 太短的残片不算（结果码、片段、草稿）


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="results/anad_impact.json")
    ap.add_argument("--min-cjk", type=int, default=MIN_CJK,
                    help="只统计不短于此长度的样本（短文本的每千字率噪声大）")
    a = ap.parse_args()

    rows, per_dir = [], defaultdict(lambda: [0, 0])
    band = defaultdict(lambda: [0, 0, 0])   # 长度带 → [n, 超阈数, 均值]
    band_sum = defaultdict(float)
    for d in sorted(ROOT.glob("results/samples_*")):
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            t = f.read_text(encoding="utf-8", errors="replace")
            n = sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")
            if n < a.min_cjk:
                continue
            v = rate_of_text(t)
            key = "<600" if n < 600 else ("600-900" if n < 900 else "900+")
            band[key][0] += 1
            band_sum[key] += v
            per_dir[d.name][1] += 1
            if v > THR:
                per_dir[d.name][0] += 1
                band[key][1] += 1
                rows.append({"dir": d.name, "file": f.name, "per1k": round(v, 2), "n_cjk": n})

    total = sum(x[1] for x in per_dir.values())
    bad = sum(x[0] for x in per_dir.values())
    print("样本总量：%d 份（≥%d 汉字）；超阈 %.2f/千字 的有 %d 份（占 %.1f%%）\n" % (
        total, a.min_cjk, THR, bad, 100.0 * bad / max(total, 1)))

    print("按长度带（看短文本是不是噪声源）：")
    print("%-8s %6s %6s %8s %8s" % ("长度带", "份数", "超阈", "超阈率", "均值"))
    for k in ("<600", "600-900", "900+"):
        n, b = band[k][0], band[k][1]
        if n:
            print("%-8s %6d %6d %7.1f%% %8.2f" % (k, n, b, 100.0 * b / n, band_sum[k] / n))
    print()
    print("按目录（只列有超阈的）：")
    print("%-22s %6s %6s" % ("目录", "超阈", "总数"))
    for k, (b, n) in sorted(per_dir.items(), key=lambda kv: -kv[1][0]):
        if b:
            print("%-22s %6d %6d" % (k, b, n))

    print("\n超阈明细（前 40 份，按值降序）：")
    print("%-22s %-16s %8s %6s" % ("目录", "文件", "顶针/千", "汉字"))
    for r in sorted(rows, key=lambda r: -r["per1k"])[:40]:
        print("%-22s %-16s %8.2f %6d" % (r["dir"], r["file"], r["per1k"], r["n_cjk"]))

    out = {"threshold": THR, "total": total, "over": bad,
           "bands": {k: {"n": band[k][0], "over": band[k][1]} for k in band if band[k][0]},
           "per_dir": {k: {"over": v[0], "n": v[1]} for k, v in per_dir.items()},
           "rows": sorted(rows, key=lambda r: -r["per1k"])}

    # 阈值曲线：同一个候选轴，换个阈值，人类误杀与AI命中各是多少
    try:
        import probe_anad_axis as AX
        LIU = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
        liu = AX.windows_of(LIU.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n"), 200)
        human = list(liu)
        for nm, d in (("何夕", AX.HEXI), ("王晋康", AX.WANG), ("韩松", AX.HAN)):
            if d.exists():
                human += AX.pool_from_dir(d, 120, nm)
        allv = []
        for f in ROOT.glob("results/samples_*/*.md"):
            t = f.read_text(encoding="utf-8", errors="replace")
            if sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff") >= a.min_cjk:
                allv.append(rate_of_text(t))
        print("\n阈值曲线（人类 = 刘慈欣 200 + 三位同行各 120 个窗口，共 %d；AI = %d 份样本）：" % (
            len(human), len(allv)))
        print("%8s %12s %12s" % ("阈值", "人类误杀", "AI 命中"))
        curve = {}
        for thr in (2.0, 2.5, 3.0, 4.0, 6.0, 9.0):
            h = sum(1 for x in human if x > thr) / len(human)
            m = sum(1 for x in allv if x > thr) / max(len(allv), 1)
            curve[thr] = {"human_reject": round(h, 4), "ai_hit": round(m, 4)}
            print("%8.1f %11.1f%% %11.1f%%" % (thr, h * 100, m * 100))
        out["curve"] = curve
        out["curve_note"] = "人类池 = 全语料均匀窗口；AI 池 = results/samples_* 全部样本"
    except Exception as e:      # noqa: BLE001
        print("\n（阈值曲线跳过：%s）" % e)

    (ROOT / a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ %s" % a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
