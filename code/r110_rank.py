# -*- coding: utf-8 -*-
"""R110：合格区间内的排序——三份「在带或贴带」的样本互比。

  g1  = results/samples_r110/g1.md   粮站验质（Δ P74.5）
  s1k = results/samples_r105/s1k.md  变电所（Δ P55.7，在带内）
  s2k = results/samples_r105/s2k.md  泵房加氯（Δ P80.5，贴带）

3 对 × 双向 × 4 重复 = 24 读数；框架 L；官方 deepseek-flash，cap=512。
排名用 B 位胜率（对 A/A 基线 100% 答 A 而言，只有 B 位是内容信号，见 §44）。

用法：python code/r110_rank.py [tally]
"""
from __future__ import annotations

import json
import sys
import time
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8")

import program_r53 as P                                    # noqa: E402
from r103_pairwise import cut800                           # noqa: E402

STORE = ROOT / "results" / "r110_rank.json"
CAP = 512
FRAME = "L"
REPS = 4
ITEMS = {
    "g1": ROOT / "results" / "samples_r110" / "g1.md",
    "s1k": ROOT / "results" / "samples_r105" / "s1k.md",
    "s2k": ROOT / "results" / "samples_r105" / "s2k.md",
}
DELTA_PCT = {"g1": 74.5, "s1k": 55.7, "s2k": 80.5}     # §46/§45 已测，此处只引用


def load() -> dict:
    if STORE.exists():
        try:
            d = json.loads(STORE.read_text(encoding="utf-8"))
            if d.get("tag") == "r110":
                return d
        except Exception:                                  # noqa: BLE001
            pass
    return {"tag": "r110", "data": {}}


def save(d: dict) -> None:
    STORE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def texts() -> dict:
    return {k: cut800(p.read_text(encoding="utf-8-sig", errors="replace"))
            for k, p in ITEMS.items()}


def run() -> int:
    d = load()
    T = texts()
    pairs = list(combinations(sorted(T), 2))
    todo = [(a, b, rep, o) for a, b in pairs for rep in range(REPS) for o in ("AB", "BA")]
    print(f"配对 {len(pairs)}  读数 {len(todo)}")
    done = 0
    for a, b, rep, o in todo:
        ck = f"{a}__{b}|rep{rep}|{o}"
        if ck in d["data"]:
            continue
        left, right = (T[a], T[b]) if o == "AB" else (T[b], T[a])
        pick = P.letter(P.ask(f"{P.FRAMES[FRAME]}\n\n【A】\n{left}\n\n【B】\n{right}", cap=CAP))
        if pick not in ("A", "B"):
            print("  [skip]", ck)
            continue
        d["data"][ck] = {"a": a, "b": b, "rep": rep, "order": o, "pick": pick}
        done += 1
        if done % 4 == 0:
            save(d)
            print(f"  …{done}")
        time.sleep(1.2)
    save(d)
    print(f"新增 {done}")
    return 0


def tally() -> int:
    d = load()
    rows = list(d["data"].values())
    win = {k: [0, 0] for k in ITEMS}
    asB = {k: [0, 0] for k in ITEMS}
    for r in rows:
        a, b = r["a"], r["b"]
        a_won = (r["pick"] == "A") if r["order"] == "AB" else (r["pick"] == "B")
        item_a = a if r["order"] == "AB" else b
        item_b = b if r["order"] == "AB" else a
        for item, won in ((a, a_won), (b, not a_won)):
            win[item][0] += won
            win[item][1] += 1
        asB[item_b][0] += (r["pick"] == "B")
        asB[item_b][1] += 1
    print(f"读数 {len(rows)} 条\n")
    print(f"{'样本':6s}{'Δ百分位':>9s}{'总胜率':>8s}{'B位胜率':>9s}")
    for k in sorted(ITEMS, key=lambda x: -DELTA_PCT[x]):
        w, n = win[k]
        bw, bn = asB[k]
        print(f"{k:6s}{DELTA_PCT[k]:>8.1f}%{w/n:>8.1%}{bw/bn if bn else 0:>9.1%}")
    print("\nΔ 序（越大越远离均值）：", " > ".join(
        sorted(ITEMS, key=lambda x: -DELTA_PCT[x])))
    print("判者序（B 位胜率高→低）：", " > ".join(
        sorted(ITEMS, key=lambda x: -(asB[x][0] / asB[x][1] if asB[x][1] else 0))))
    return 0


if __name__ == "__main__":
    sys.exit(tally() if len(sys.argv) > 1 and sys.argv[1] == "tally" else run())
