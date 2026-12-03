# -*- coding: utf-8 -*-
"""辅助侧 R164：L 帧的 50% 是「稳定无分辨力」还是「样本不足」？（决定项目能否继续用 L 帧）

R163 在 L 帧测到 R101 vs 真人 = 6/12 = 50%（两侧各 3/6），与 H 帧的 16/16 截然相反。
若 50% 稳定，则 L 帧对「真人 vs 模型」**没有分辨力**，项目不能再指望它区分这两类；
若只是样本不足，扩样后应显著偏离 50%。

同时做**分辨力对照**：同一 L 帧下 R101 vs N4（判者在 H 帧上 6/6 选 R101、人评也是 R101 胜）。
  - 若 L 帧对 R101 vs N4 也 50% ⇒ L 帧整体无分辨力（钝到底）；
  - 若 L 帧能分出 R101 > N4 却分不出 R101 ≈ 真人 ⇒ **L 帧的分辨力只在有真实差距时才出现**，
    反过来说「真人 vs R101」在 L 帧看来真的没有差距，这与「文风上接近、人味上有别」的解释一致。

调用：L 帧 A/A 12（6 段 × 2）；R101 vs 真人 16（2 组 × 2 序 × 4 重复）；R101 vs N4 8（2 组 × 2 序 × 2 重复）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_aa_baseline import CANON  # noqa: E402

P.STORE = ROOT / "results" / "aux_r164.json"
L = P.FRAMES["L"]
REAL = {
    "p1": (ROOT / "results/samples_r97/s1n12.md", ROOT / "evals/blind/r6/src/s1.txt"),
    "p2": (ROOT / "results/samples_r97/s2n12.md", ROOT / "evals/blind/r6/src/s2.txt"),
}
N4 = {
    "p1": (ROOT / "results/samples_r97/s1n12.md", ROOT / "results/eval_texts_h6/n4_s1.md"),
    "p2": (ROOT / "results/samples_r97/s2n12.md", ROOT / "results/eval_texts_h6/n4_s2.md"),
}


def tally(doc: dict, rnd: str, label: str) -> None:
    rows = {k: v for k, v in doc["data"].get(rnd, {}).items() if isinstance(v, dict)}
    ab = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa = sum(1 for v in ab if v["pick"] == "A")
    wb = sum(1 for v in ba if v["pick"] == "B")
    n = len(ab) + len(ba)
    tot = wa + wb
    print(f"{label}: 左臂@A {wa}/{len(ab)}、@B {wb}/{len(ba)}；合计 {tot}/{n} = "
          f"{(tot / n if n else 0):.0%}")


def main() -> None:
    doc = P.load()
    for name, p in CANON.items():
        t = p.read_text(encoding="utf-8")
        for rep in range(2):
            k = f"{name}|r{rep}"
            if P.get(doc, "AA_L164", k) is None:
                P.put(doc, "AA_L164", k, {"pick": P.letter(P.ask(f"{L}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                                cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_L164", {}).values() if isinstance(v, dict)]
    print(f"L 帧 A/A：A={ps.count('A')}/{len(ps)} = {ps.count('A') / max(len(ps), 1):.0%}")

    pairs_real, pairs_n4 = [], []
    for name, (a, b) in REAL.items():
        x = a.read_text(encoding="utf-8")
        for rep in range(4):
            pairs_real.append((f"{name}|r{rep}", x, b.read_text(encoding="utf-8")))
    for name, (a, b) in N4.items():
        x = a.read_text(encoding="utf-8")
        for rep in range(2):
            pairs_n4.append((f"{name}|r{rep}", x, b.read_text(encoding="utf-8")))

    P.run(doc, "R164real", pairs_real, {"L": L}, "deepseek-flash", "左臂=R101")
    P.run(doc, "R164n4", pairs_n4, {"L": L}, "deepseek-flash", "左臂=R101")
    print()
    tally(doc, "R164real", "L 帧 R101 vs 真人（人评：真人 6:0 胜）")
    tally(doc, "R164n4", "L 帧 R101 vs N4（H 帧与人评：R101 胜）  ")


if __name__ == "__main__":
    main()
