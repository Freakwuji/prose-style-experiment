# -*- coding: utf-8 -*-
"""辅助侧 R179：L 帧的 3×3 矩阵补最后一格（真人 vs N4）。

已知两格：
  真人 vs R101 → 8/16 = 50%，且**零翻默认**（R163/R164）⇒ 判不出
  R101 vs N4   → 8/8 = 100%，两侧都翻（R164）        ⇒ 判得出
缺的一格决定 L 帧的性质：
  若 真人 vs N4 也是 8/8 ⇒ 顺序为 真人 ≈ R101 > N4，**与人类排序一致**，L 帧只是分辨率低；
  若 真人 vs N4 也是 50%/零翻 ⇒ L 帧只把 R101 与「一切」分开，即它追的不是刘慈欣文风而是 R101 这一路。

设计：2 组配对（s1/s2）× 2 序 × 3 重复 = 12 次；另 4 段 A/A 基线。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r179.json"
L = P.FRAMES["L"]
REAL = [ROOT / f"evals/blind/r6/src/s{i}.txt" for i in (1, 2)]
N4 = [ROOT / f"results/eval_texts_h6/n4_s{i}.md" for i in (1, 2)]


def main() -> None:
    doc = P.load()
    texts = {f"real{i}": p.read_text(encoding="utf-8") for i, p in enumerate(REAL, 1)}
    texts.update({f"n4{i}": p.read_text(encoding="utf-8") for i, p in enumerate(N4, 1)})

    for k, t in texts.items():
        if P.get(doc, "AA_L179", k) is None:
            P.put(doc, "AA_L179", k, {"pick": P.letter(P.ask(f"{L}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                            cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_L179", {}).values() if isinstance(v, dict)]
    print(f"A/A 基线：A={ps.count('A')}/{len(ps)} = {ps.count('A') / max(len(ps), 1):.0%}")

    pairs = []
    for i in (1, 2):
        for rep in range(3):
            pairs.append((f"p{i}|r{rep}", texts[f"real{i}"], texts[f"n4{i}"]))   # 左臂=真人
    P.run(doc, "R179C", pairs, {"L": L}, "deepseek-flash", "左臂=真人·刘慈欣")

    rows = {k: v for k, v in doc["data"].get("R179C", {}).items() if isinstance(v, dict)}
    ab = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wA = sum(1 for v in ab if v["pick"] == "A")
    wB = sum(1 for v in ba if v["pick"] == "B")
    print(f"\n【关键读数】真人在 A 位胜 {wA}/{len(ab)}；真人在 B 位翻默认 {wB}/{len(ba)}")
    for i in (1, 2):
        r = {k: v for k, v in rows.items() if k.startswith(f"p{i}|")}
        a = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
        b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
        print(f"  p{i}: @A {sum(1 for v in a if v['pick'] == 'A')}/{len(a)}"
              f"  @B {sum(1 for v in b if v['pick'] == 'B')}/{len(b)}")
    print("\n判读：@A 与 @B 合计若 ≈8/12 且 @B 有翻默认 ⇒ 真人胜；若 @B=0 ⇒ 只能读「无信息」。")


if __name__ == "__main__":
    main()
