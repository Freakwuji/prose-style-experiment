# -*- coding: utf-8 -*-
"""A 线既有臂清单（只读，零调用）。

目的：按 `plans/326` §7.2 的新规则——**判"不可判定"或"需要新批"之前，先盘一遍既有臂**。
输出每条臂的：份数、场景（从文件名 sNcM 取）、关键中位、三档率。

用法：
  python -X utf8 code/qa_inventory.py                    # 只列 n>=100 的臂
  python -X utf8 code/qa_inventory.py --min 40 --json qa_inventory
"""
from __future__ import annotations

import argparse
import glob
import json
import pathlib
import re
import statistics as st
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import qa_metrics as Q  # noqa: E402

BASE = Q.BASE
SCENE = re.compile(r"s(\d+)c\d+\.md$", re.I)


def scan(min_n: int):
    rows = []
    for d in sorted(glob.glob(str(BASE / "a_*"))):
        p = pathlib.Path(d)
        if not p.is_dir():
            continue
        files = sorted(glob.glob(str(p / "*.md")))
        if len(files) < min_n:
            continue
        scenes = sorted({int(m.group(1)) for f in files if (m := SCENE.search(f))})
        data = Q.load(p.name)
        if not data:
            continue
        L = [r["len"] for r in data]
        n = len(data)
        gate = sum(1 for r in data if 600 <= r["len"] <= 900) / n
        clean = sum(1 for r in data if 600 <= r["len"] <= 900 and r["C3"] == 0) / n
        strict = sum(
            1
            for r in data
            if 600 <= r["len"] <= 900 and r["C3"] == 0 and 39.1 <= r["O3c"] <= 78.3
        ) / n
        rows.append(
            dict(
                tag=p.name,
                n=n,
                scenes=scenes,
                len=st.median(L),
                len_sd=st.pstdev(L) if n > 1 else 0.0,
                O3c=st.median([r["O3c"] for r in data]),
                C3=st.median([r["C3"] for r in data]),
                S1=st.median([r["S1"] for r in data]),
                C=st.median([r["C"] for r in data]),
                ci=st.median([r["ci"] for r in data]),
                gate=gate,
                clean=clean,
                strict=strict,
            )
        )
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=100)
    ap.add_argument("--json", default="")
    a = ap.parse_args()

    rows = scan(a.min)
    rows.sort(key=lambda r: (-r["n"], r["tag"]))
    print(
        "%-28s %4s %-8s %6s %6s %8s %6s %7s %6s %6s %6s"
        % ("臂", "n", "场景", "中位len", "SD", "O3c", "C3", "S1", "C", "门%", "干净%")
    )
    for r in rows:
        print(
            "%-28s %4d %-8s %6.0f %6.1f %8.2f %6.2f %7.2f %6.2f %6.1f %6.1f"
            % (
                r["tag"],
                r["n"],
                ",".join(str(s) for s in r["scenes"]),
                r["len"],
                r["len_sd"],
                r["O3c"],
                r["C3"],
                r["S1"],
                r["C"],
                100 * r["gate"],
                100 * r["clean"],
            )
        )
    print("\n共 %d 条臂（n>=%d）" % (len(rows), a.min))
    by_scene = {}
    for r in rows:
        for s in r["scenes"]:
            by_scene[s] = by_scene.get(s, 0) + r["n"]
    print("按场景累计份数：%s" % by_scene)

    if a.json:
        p = pathlib.Path("results") / (a.json.replace(".json", "") + ".json")
        p.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        print("落盘：%s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
