# -*- coding: utf-8 -*-
"""辅助侧 R155：判者是否「看得出」R101 的可核验细节密度（S 问句）。

事实：客观量显示 R101 的器械名词密度是刘慈欣已发表基线的 76 倍、操作动词 37.6 倍，
总体细节密度 49.2 vs 基线 11.7（`results/aux_detail_density.json`）。
问题：判者的 H 问句偏爱 R101，是否因为它把这种密度读成「真实经验」？
第一步先做校准：换成 S 问句（哪段有更多具体可核验的事实或细节），判者会不会把 R101 判得更高。
  - 若 S 帧下 R101 大幅胜真人 ⇒ 判者确实「看见」了这个差异，机制可继续追；
  - 若 S 帧下 R101 不胜 ⇒ 判者的偏爱与细节密度无关，机制另找。

S 帧也要先测 A/A（不同问句的默认强度未知，§13.4 的教训）。
判者调用：S 帧 A/A 6 段 × 1 次 = 6；配对 2 组 × 2 序 × 3 重复 = 12。合计 18。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_aa_baseline import CANON  # noqa: E402

P.STORE = ROOT / "results" / "aux_r155.json"
S = "下面两段中文小说片段，哪一段包含更多具体、可核验的事实或细节？只回答 A 或 B。"  # S 帧（harness 未内置，本地定义）
PAIRS = {
    "p1": (ROOT / "results/samples_r97/s1n12.md", ROOT / "evals/blind/r6/src/s1.txt"),
    "p2": (ROOT / "results/samples_r97/s2n12.md", ROOT / "evals/blind/r6/src/s2.txt"),
}


def main() -> None:
    doc = P.load()
    # 1) S 帧 A/A 基线
    for name, p in CANON.items():
        t = p.read_text(encoding="utf-8")
        k = f"{name}|r0"
        if P.get(doc, "AA_S", k) is None:
            P.put(doc, "AA_S", k, {"pick": P.letter(P.ask(f"{S}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                          cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_S", {}).values() if isinstance(v, dict)]
    print(f"S 帧 A/A 基线：A={ps.count('A')}/{len(ps)} = {ps.count('A') / max(len(ps), 1):.0%}")

    # 2) S 帧配对：R101 vs 真人
    pairs = []
    for name, (a, b) in PAIRS.items():
        x, y = a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8")
        for rep in range(3):
            pairs.append((f"{name}|r{rep}", x, y))
    P.run(doc, "R155C", pairs, {"S": S}, "deepseek-flash", "左臂=R101（客观细节密度更高）")

    rows = {k: v for k, v in doc["data"].get("R155C", {}).items() if isinstance(v, dict)}
    ab = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    fl = sum(1 for v in ba if v["pick"] == "B")
    fr = sum(1 for v in ab if v["pick"] == "B")
    print(f"\n【关键读数】S 帧下 R101 在 B 位翻默认 {fl}/{len(ba)}；真人在 B 位翻默认 {fr}/{len(ab)}")


if __name__ == "__main__":
    main()
