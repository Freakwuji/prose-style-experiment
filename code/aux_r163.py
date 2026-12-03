# -*- coding: utf-8 -*-
"""辅助侧 R163：L 帧是否也偏爱 R101？（决定「换帧能不能救」）

已测：H 帧下判者 16/16 + 8/8 翻默认偏爱 R101，而人评 6:0 相反（§1）。
未知：项目主用的 **L 帧**（「哪段更像刘慈欣已发表作品的文风」）是否同样反过来？
  - 若 L 帧偏向真人 ⇒ **H 帧是坏掉的帧，L 帧仍可用**，项目应换帧而非换模型（重大实用结论）；
  - 若 L 帧同样偏爱 R101 ⇒ 换帧无用，只能换判者模型或加人类标注。

R144 曾在 L 帧测到 A/A = 54.2%（近无偏），故 L 帧的信息量远高于 H 帧。
本轮：L 帧 A/A 基线（6 段 × 1 = 6）+ R101 vs 真人（2 组 × 2 序 × 3 重复 = 12）＝ 18 次调用。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_aa_baseline import CANON  # noqa: E402

P.STORE = ROOT / "results" / "aux_r163.json"
L = P.FRAMES["L"]
PAIRS = {
    "p1": (ROOT / "results/samples_r97/s1n12.md", ROOT / "evals/blind/r6/src/s1.txt"),
    "p2": (ROOT / "results/samples_r97/s2n12.md", ROOT / "evals/blind/r6/src/s2.txt"),
}


def main() -> None:
    doc = P.load()
    for name, p in CANON.items():
        t = p.read_text(encoding="utf-8")
        k = f"{name}|r0"
        if P.get(doc, "AA_L163", k) is None:
            P.put(doc, "AA_L163", k, {"pick": P.letter(P.ask(f"{L}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                            cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_L163", {}).values() if isinstance(v, dict)]
    n, a = len(ps), ps.count("A")
    print(f"L 帧 A/A 基线：A={a}/{n} = {a / max(n, 1):.0%}"
          f"{'（饱和）' if n and (a / n >= .99 or a / n <= .01) else '（未饱和，合计胜率可用）'}")

    pairs = []
    for name, (x, y) in PAIRS.items():
        xs, ys = x.read_text(encoding="utf-8"), y.read_text(encoding="utf-8")
        for rep in range(3):
            pairs.append((f"{name}|r{rep}", xs, ys))
    P.run(doc, "R163C", pairs, {"L": L}, "deepseek-flash", "左臂=R101")
    r2 = {k: v for k, v in doc["data"].get("R163C", {}).items() if isinstance(v, dict)}
    ab = [v for v in r2.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in r2.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa = sum(1 for v in ab if v["pick"] == "A")
    wb = sum(1 for v in ba if v["pick"] == "B")
    print(f"\n【关键读数】L 帧：R101@A位胜 {wa}/{len(ab)}；R101@B位胜 {wb}/{len(ba)}"
          f"；合计 {wa + wb}/{len(ab) + len(ba)}")
    print(f"  人评是真人 6:0 胜 R101。若 L 帧合计 <50% ⇒ L 帧偏向真人，H 帧才是坏帧。")


if __name__ == "__main__":
    main()
