# -*- coding: utf-8 -*-
"""R105：同一装置再抽 4 份——「满分」是能力还是运气？

## 问题
`plans/64` 发现 R103-s1b 在 H 带 14/14 全过。但 R103 同装置的另一份（s2n14）只过 8/13。
**n=1 的满分不能当能力**。本脚本用同样的装置、同样的模型温度，只换种子，再抽 4 份，
把「一份满分」变成「一个通过率」。

## 做法
- 装置：`results/prompts_r103/s1n14.txt`（场景一）与 `s2n14.txt`（场景二），一字不改；
- 每场景 2 份，种子 1404–1407；
- 判读：H 带（像不像人）与 L 带（像不像刘慈欣）各算一遍在带根数，外加候选顶针轴（>4.0 判拒）。

用法：python -X utf8 code/r105_repro.py [--n 2] [--dry-run]
输出：results/samples_r105/*.md、results/r105_repro.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_r102 as GEN          # noqa: E402
import gate_axes as G           # noqa: E402
from probe_defects import rate_of_text   # noqa: E402

OUT = ROOT / "results" / "samples_r105"
GATE = json.loads((ROOT / "results" / "gate.json").read_text(encoding="utf-8"))
THR_ANAD = 4.0
SCENES = [("s1", "results/prompts_r103/s1n14.txt"), ("s2", "results/prompts_r103/s2n14.txt")]


def score(text: str) -> dict:
    ax = G.axes(text) or {}
    r = {}
    for band in ("L", "H"):
        st = GATE["bands"][band]["stats"]
        out = [k for k in G.ALL_AXES if k in ax and not (st[k]["p10"] <= ax[k] <= st[k]["p90"])]
        r[band] = {"in13": len(G.ALL_AXES) - len(out), "out": out}
    anad = rate_of_text(text)
    r["anad"] = round(anad, 2)
    r["anad_reject"] = anad > THR_ANAD
    r["n_cjk"] = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    return r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    rows, stamp = [], []
    seed = 1403
    for scene, rel in SCENES:
        prompt = (ROOT / rel).read_text(encoding="utf-8")
        for k in range(a.n):
            seed += 1
            name = "%s_r%d.md" % (scene, seed)
            if a.dry_run:
                print("   %-14s 种子 %d（dry-run）" % (name, seed))
                continue
            txt, secs = GEN.call(prompt, seed)
            (OUT / name).write_text(txt + "\n", encoding="utf-8")
            s = score(txt)
            s["file"] = name
            s["seconds"] = round(secs, 1)
            rows.append(s)
            stamp.append({"file": name, "model": GEN.MODEL, "temperature": GEN.TEMP, "seed": seed,
                          "device": rel,
                          "prompt_sha16": hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16]})
            print("   %-14s %4d 汉字  H %2d/13  L %2d/13  顶针 %.2f  %.1fs" % (
                name, s["n_cjk"], s["H"]["in13"], s["L"]["in13"], s["anad"], secs))

    if a.dry_run:
        return 0

    # 把已有三份 R103 也一起算，得到「同装置 7 份」的通过率
    old = ["results/samples_r103/s1n14.md", "results/samples_r103/s2n14.md",
           "results/samples_r103/s1n14b.md"]
    for rel in old:
        txt = (ROOT / rel).read_text(encoding="utf-8")
        s = score(txt)
        s["file"] = Path(rel).name
        s["seconds"] = None
        rows.append(s)

    print("\n同装置（R103）全部 %d 份，按 H 带（像人）看：" % len(rows))
    print("%-14s %6s %8s %8s %8s %s" % ("文件", "汉字", "H 在带", "L 在带", "顶针/千", "出带项（H）"))
    for r in sorted(rows, key=lambda r: -r["H"]["in13"]):
        print("%-14s %6d %5d/13 %5d/13 %8.2f %s" % (
            r["file"], r["n_cjk"], r["H"]["in13"], r["L"]["in13"], r["anad"],
            "、".join(r["H"]["out"]) or "—"))

    full = [r["file"] for r in rows if r["H"]["in13"] == len(G.ALL_AXES) and not r["anad_reject"]]
    ge12 = [r["file"] for r in rows if r["H"]["in13"] >= 12]
    print("\n复现率：")
    print("  14/14 全过（H 13 轴 + 顶针）：%d/%d  %s" % (
        len(full), len(rows), "、".join(full) or "无"))
    print("  ≥12/13 轴在带：%d/%d  %s" % (len(ge12), len(rows), "、".join(ge12) or "无"))
    print("  顶针超阈：%d/%d" % (sum(1 for r in rows if r["anad_reject"]), len(rows)))

    out = {"device": "results/prompts_r103/{s1n14,s2n14}.txt", "threshold_anad": THR_ANAD,
           "rows": rows, "stamp": stamp,
           "full_pass": full, "ge12": ge12}
    (ROOT / "results" / "r105_repro.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "stamp.json").write_text(json.dumps(stamp, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n→ results/r105_repro.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
