# -*- coding: utf-8 -*-
"""辅助侧 R175：极端引述体 vs 中等叙事对话——判者惩罚的是「对话多」还是「不是叙事」？

R173：极端高对话（dr 0.95/0.88/0.86，实为听证会/引述体）对零对话窗口，低对话胜 10/12。
R174：中高对话（dr 0.64/0.43/0.39）对零对话，50/50 —— 不复现。
两种解释并存：
  A. 剂量效应：只有 dr 很高时才触发（但 R174 的 0.64 也不低）；
  B. 体裁效应：只有「引述体/非叙事」才被惩罚，与对话占比本身无关。

鉴别：**直接让极端段对中等叙事段**（不再以零对话为参照）。
  - 若中等段稳定胜 ⇒ 支持 B（引述体被惩罚），也解释了 R173 与 R174 的差异；
  - 若极端段胜或打平 ⇒ B 不成立，A 也无支持，对话线索整体作废。

调用：2 组配对 × 2 序 × 2 重复 = 8 次 + AA 4 次 = 12 次。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_r173 import pool  # noqa: E402

P.STORE = ROOT / "results" / "aux_r175.json"
H = P.FRAMES["H"]


def main() -> None:
    rows = pool()
    extreme = rows[:2]                                    # dr ≈ 0.95 / 0.88
    mid = [r for r in rows if 0.3 <= r["dr"] <= 0.5][:2]  # 叙事内中等对话
    print(f"极端引述体 dr={[round(r['dr'], 2) for r in extreme]}  中等叙事 dr={[round(r['dr'], 2) for r in mid]}")
    for r in extreme:
        print(f"  极端 {r['dr']:.2f} {r['text'][:26]}…")
    for r in mid:
        print(f"  中等 {r['dr']:.2f} {r['text'][:26]}…")

    doc = P.load()
    for i in range(2):
        for side, t in (("ex", extreme[i]["text"]), ("mid", mid[i]["text"])):
            k = f"w{i}|{side}"
            if P.get(doc, "AA_H175", k) is None:
                P.put(doc, "AA_H175", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                                cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_H175", {}).values() if isinstance(v, dict)]
    print(f"\nAA 基线：A={ps.count('A')}/{len(ps)} = {ps.count('A') / max(len(ps), 1):.0%}")

    pairs = []
    for i in range(2):
        for rep in range(2):
            pairs.append((f"w{i}|r{rep}", extreme[i]["text"], mid[i]["text"]))   # 左臂=极端引述体
    P.run(doc, "R175C", pairs, {"H": H}, "deepseek-flash", "左臂=极端引述体（dr≈0.9）")
    r2 = {k: v for k, v in doc["data"].get("R175C", {}).items() if isinstance(v, dict)}
    ab = [v for v in r2.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in r2.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    f_ex = sum(1 for v in ba if v["pick"] == "B")   # 极端段在 B 位翻默认
    f_mid = sum(1 for v in ab if v["pick"] == "B")  # 中等段在 B 位翻默认
    print(f"\n【关键读数】极端引述体在 B 位翻默认 {f_ex}/{len(ba)}；中等叙事在 B 位翻默认 {f_mid}/{len(ab)}")
    print("  若 f_mid 明显 > f_ex ⇒ 支持「惩罚引述体而非对话量」；若两者相近 ⇒ 对话线索整体作废。")


if __name__ == "__main__":
    main()
