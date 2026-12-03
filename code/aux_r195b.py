# -*- coding: utf-8 -*-
"""辅助侧 R195b：零翻结果是否稳定？——补测「无信息」的可靠性。

R195 已证：两对已知**有信号**的配对，四个区块全部 6/6（配对判定零方差）。
但规程里「零翻 = 无信息」的结论若本身不稳，同样会误导。本轮补测一个已知**零翻**的配对：
  真人-s3 vs 真人-s4（缺口约 0.7–1.0，R186 P4 与 §43 L6 均为零翻）

【预注册，判据按每区块 6 次核算】
  预测：两个区块都保持零翻（@B == 0）。
  判据：两区块皆零翻 ⇒ 「无信息」结论可靠，规程可用「一次零翻即判无信息」；
        任一区块出现双侧信号 ⇒ 零翻不可靠，必须「跑两次都零翻才判无信息」。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r195b.json"
L = P.FRAMES["L"]
F = {"s3": ROOT / "evals/blind/r6/src/s3.txt", "s4": ROOT / "evals/blind/r6/src/s4.txt"}
BLOCKS = 2


def tally(doc, blk: int) -> tuple:
    pre = f"N{blk}|"
    rows = {k: v for k, v in doc["data"].get("R195B", {}).items() if isinstance(v, dict) and k.startswith(pre)}
    x = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    y = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    return sum(1 for v in x if v["pick"] == "A"), len(x), sum(1 for v in y if v["pick"] == "B"), len(y)


def main() -> None:
    print("【预注册】真人-s3 vs 真人-s4（已知零翻）两个区块均须 @B == 0\n")
    doc = P.load()
    txt = {k: p.read_text(encoding="utf-8") for k, p in F.items()}
    shapes = []
    for blk in range(BLOCKS):
        pairs = [(f"N{blk}|r{rep}", txt["s3"], txt["s4"]) for rep in range(3)]
        P.run(doc, "R195B", pairs, {"L": L}, "deepseek-flash", "左臂=真人-s3")
        wa, na, wb, nb = tally(doc, blk)
        z = wb == 0
        shapes.append(z)
        print(f"  区块{blk}: @A {wa}/{na}、@B {wb}/{nb} ⇒ {wa + wb}/{na + nb}  {'零翻·无信息' if z else '⚠ 出现翻默认'}")
    print(f"\n判据：{'✅ 两区块皆零翻，无信息结论可靠' if all(shapes) else '❌ 零翻不稳，须跑两次'}")


if __name__ == "__main__":
    main()
