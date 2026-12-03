# -*- coding: utf-8 -*-
"""辅助侧 R154：R101 vs N4，判者是否复现人评方向（人评 R101 4:2 胜 N4）。

为什么重要：判者对 R101 vs 真人刘是 16/16 偏爱 R101，而人评是 6:0 偏爱真人。
若判者**同意**人评的 R101>N4 却又**反对**人评的 真人>R101，则判者的错位不是「整体刻度偏了」，
而是「在某个特定维度上把 R101 排太高」——这能收窄寻找错位来源的范围。

基线：AA_H 在这 6 段材料上 12/12 = 100% 饱和 ⇒ 只看「R101 在 B 位时能否翻掉默认」。
判者调用：2 配对 × 2 序 × 3 重复 = 12。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r154.json"
H = P.FRAMES["H"]
PAIRS = {
    "p1": (ROOT / "results/samples_r97/s1n12.md", ROOT / "results/eval_texts_h6/n4_s1.md"),
    "p2": (ROOT / "results/samples_r97/s2n12.md", ROOT / "results/eval_texts_h6/n4_s2.md"),
}


def main() -> None:
    doc = P.load()
    pairs = []
    for name, (a, b) in PAIRS.items():
        x, y = a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8")
        for rep in range(3):
            pairs.append((f"{name}|r{rep}", x, y))
    P.run(doc, "R154C", pairs, {"H": H}, "deepseek-flash", "左臂=R101（人评认为它胜 N4）")
    rows = {k: v for k, v in doc["data"].get("R154C", {}).items() if isinstance(v, dict)}
    ab = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    fl_r101 = sum(1 for v in ba if v["pick"] == "B")   # R101 在 B 位翻掉默认 ⇒ 判者明确选 R101
    fl_n4 = sum(1 for v in ab if v["pick"] == "B")     # N4 在 B 位翻掉默认 ⇒ 判者明确选 N4
    print(f"\n【关键读数】R101 在 B 位翻默认 {fl_r101}/{len(ba)}；N4 在 B 位翻默认 {fl_n4}/{len(ab)}")
    print(f"  （默认=选 A；翻=明确选另一侧。基线同文 100% 选 A。）")


if __name__ == "__main__":
    main()
