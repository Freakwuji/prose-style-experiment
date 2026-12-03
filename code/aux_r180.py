# -*- coding: utf-8 -*-
"""辅助侧 R180：L 帧顶端的定位——R101 是特例，还是所有合格生成物都在顶端？

已知（§29）：真人 ≈ R101 ≫ N4。缺口：其他生成臂落在哪一格？
  若 r109 / r145 也并列顶端 ⇒ L 帧只能筛掉 N4 那一档，无法在合格生成物之间选择；
  若真人在 L 帧上也压过这些臂 ⇒ R101 是特例（与真人并列），这对「用哪个生成臂」有直接含义。

设计：2 组配对 × 2 序 × 3 重复 = 12 次；4 段 A/A 抽查 4 次。共 16 次。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r180.json"
L = P.FRAMES["L"]
TEXTS = {
    "real1": ROOT / "evals/blind/r6/src/s1.txt",
    "real2": ROOT / "evals/blind/r6/src/s2.txt",
    "r109": ROOT / "results/samples_r109/base_1.md",
    "r145": ROOT / "results/samples_r145/qwen38flash_1.md",
}
PAIRS = [("p1", "real1", "r109"), ("p2", "real2", "r145")]


def tally(doc, pid: str) -> str:
    r = {k: v for k, v in doc["data"].get("R180C", {}).items() if isinstance(v, dict) and k.startswith(f"{pid}|")}
    a = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa, wb = sum(1 for v in a if v["pick"] == "A"), sum(1 for v in b if v["pick"] == "B")
    tag = "内容偏好（两侧一致）" if wa > 0 and wb > 0 else ("位置锁定/单侧" if (wa == 0) != (wb == 0) else "无信号")
    return f"左臂 @A {wa}/{len(a)}、@B {wb}/{len(b)} ⇒ {wa + wb}/{len(a) + len(b)}  {tag}"


def main() -> None:
    doc = P.load()
    txt = {k: p.read_text(encoding="utf-8") for k, p in TEXTS.items()}
    for k, v in txt.items():
        print(f"{k}: {len(v)} 字符")

    for k, t in txt.items():
        key = f"{k}|r0"
        if P.get(doc, "AA_L180", key) is None:
            P.put(doc, "AA_L180", key, {"pick": P.letter(P.ask(f"{L}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                              cap=512, effort="none"))})
    aa = [v["pick"] for v in doc["data"].get("AA_L180", {}).values() if isinstance(v, dict)]
    print(f"A/A 抽查：A={aa.count('A')}/{len(aa)}（§29 的 L 帧基线为 15/16=94%）")

    pairs = [(f"{pid}|r{rep}", txt[l], txt[rr]) for pid, l, rr in PAIRS for rep in range(3)]
    P.run(doc, "R180C", pairs, {"L": L}, "deepseek-flash", "左臂=真人 · 右臂=生成臂")
    for pid, l, rr in PAIRS:
        print(f"{pid}（{l} vs {rr}）: {tally(doc, pid)}")

    print("\n判读：右臂若与真人打平或反超 ⇒ 该臂也在 L 帧顶端并列，L 帧无法在合格生成物之间选择。")


if __name__ == "__main__":
    main()
