# -*- coding: utf-8 -*-
"""辅助侧 R184：L 帧数据的离线复算与统一汇总（零判者调用）。

目的：把散在各轮 store 里的 L 帧读数按**配对**重新聚合，回答两件事——
  1. 关键主张「L 帧分不开 真人 与 R101」在**几个参照段**上成立？每段的 @A/@B/翻默认各是多少？
  2. 所有 A/A 基线合并后的默认方向与稳定性（口径统一：一个「翻默认」= 左臂在 B 位仍胜）。

口径约定（与 §27.5 一致）：
  @A = 左臂在 A 位时的胜数；@B = 左臂在 B 位时的胜数（= 翻默认次数）；
  只有当 @A>0 且 @B>0 时才算「内容偏好」；@B==0 且 @A==n 时是「A 位锁 ⇒ 无信息」。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

STORES = {
    "R163C": "aux_r163.json", "R164real": "aux_r164.json", "R164n4": "aux_r164.json",
    "R165C": "aux_r165.json", "R179C": "aux_r179.json", "R180C": "aux_r180.json",
    "R180B": "aux_r180.json", "R182C": "aux_r182.json", "R183C": "aux_r183.json",
}
AA_STORES = {"AA_L163": "aux_r163.json", "AA_L164": "aux_r164.json", "AA_L179": "aux_r179.json",
             "AA_L180": "aux_r180.json", "AA_L182": "aux_r182.json", "AA_L183": "aux_r183.json"}


def load(fn: str) -> dict:
    p = ROOT / "results" / fn
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    return d.get("data", d)


def cells(blk: dict) -> dict:
    """把一轮的条目按 配对前缀 聚合成 {pair: (winA, nA, winB, nB)}。"""
    out: dict[str, list] = {}
    for k, v in blk.items():
        if not isinstance(v, dict) or v.get("pick") not in ("A", "B"):
            continue
        pid = k.split("|")[0]
        s = out.setdefault(pid, [0, 0, 0, 0])
        if v.get("left_is_A"):
            s[1] += 1
            s[0] += int(v["pick"] == "A")
        else:
            s[3] += 1
            s[2] += int(v["pick"] == "B")
    return {p: tuple(s) for p, s in out.items()}


def main() -> None:
    print("=== A/A 基线合并（L 帧）===")
    tot_a = tot_n = 0
    for aa, fn in AA_STORES.items():
        blk = load(fn).get(aa, {})
        picks = [v["pick"] for v in blk.values() if isinstance(v, dict) and v.get("pick") in ("A", "B")]
        if not picks:
            continue
        tot_a += picks.count("A")
        tot_n += len(picks)
        print(f"  {aa:8s} A={picks.count('A')}/{len(picks)} = {picks.count('A') / len(picks):.0%}")
    print(f"  合计：A={tot_a}/{tot_n} = {tot_a / tot_n:.0%}  ⇒ 默认方向 = A 位\n")

    print("=== L 帧内容对照（按配对）===")
    rows = []
    for rnd, fn in STORES.items():
        blk = load(fn).get(rnd, {})
        for pid, (wa, na, wb, nb) in sorted(cells(blk).items()):
            tot, n = wa + wb, na + nb
            if n == 0:
                continue
            if wa > 0 and wb > 0:
                kind = "内容偏好"
            elif wa == 0 and wb == 0:
                kind = "两侧皆输(反向)"
            elif wb == 0:
                kind = "A位锁·无信息"
            else:
                kind = "偏置"
            rows.append((rnd, pid, wa, na, wb, nb, tot, n, kind))
    print(f"{'轮次':9s} {'配对':6s} {'@A':>6s} {'@B':>6s} {'合计':>7s}  形态")
    for rnd, pid, wa, na, wb, nb, tot, n, kind in rows:
        print(f"{rnd:9s} {pid:6s} {wa}/{na:<4d} {wb}/{nb:<4d} {tot:3d}/{n:<3d}   {kind}")
    inf = sum(1 for r in rows if r[-1] == "内容偏好")
    print(f"\n携带信息的配对 {inf}/{len(rows)}；零信息（A位锁）{sum(1 for r in rows if r[-1] == 'A位锁·无信息')}/{len(rows)}")

    # 关键主张：真人 vs R101 的四个参照段
    print("\n=== 关键主张：真人 vs R101（L 帧）跨参照段 ===")
    key = [r for r in rows if r[0] in ("R164real", "R165C")]
    for rnd, pid, wa, na, wb, nb, tot, n, kind in key:
        print(f"  {rnd} {pid}: @A {wa}/{na}、@B {wb}/{nb} ⇒ {tot}/{n}  {kind}")
    s = sum(r[6] for r in key), sum(r[7] for r in key)
    print(f"  四段合计：{s[0]}/{s[1]} = {s[0] / s[1]:.0%}")


if __name__ == "__main__":
    main()
