# -*- coding: utf-8 -*-
"""辅助侧 R185：对「L 帧 = 段落质量排序器」的**预注册**检验。

§34 的机制解释是事后对齐（用已知配对结果去比对已知绝对分），按本会话自己的规矩不算证据。
本轮先固定预测、再跑，方向若不符即判机制失败。

【预注册，运行前写定】
依据 R166 绝对打分（每篇 3 次）：真人-s1 = 9.00、R101-s2 = 6.67、真人-s4 = 5.00。
  P1：真人-s1 vs 真人-s4（差 4.00）⇒ 预测 **真人-s1 双侧全胜**，判据：≥10/12 且 @A>0 且 @B>0。
  P2：R101-s2 vs 真人-s4（差 1.67）⇒ 预测 **R101-s2 胜**，判据：≥9/12 且 @A>0 且 @B>0。
  若 P2 出现零翻默认 ⇒ 缺口 1.67 已低于 L 帧的分辨下限，记为「质量驱动存在但有门槛」。
  P1 若失败（<10/12 或零翻）⇒ 「质量驱动」解释被推翻，§34.3 降为未验证假设。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r185.json"
L = P.FRAMES["L"]
TEXTS = {
    "real1": ROOT / "evals/blind/r6/src/s1.txt",
    "real4": ROOT / "evals/blind/r6/src/s4.txt",
    "r101b": ROOT / "results/samples_r97/s2n12.md",
}
PAIRS = [("P1", "real1", "real4"), ("P2", "r101b", "real4")]   # 左臂=预测胜者


def tally(doc, pid: str) -> tuple:
    r = {k: v for k, v in doc["data"].get("R185C", {}).items() if isinstance(v, dict) and k.startswith(f"{pid}|")}
    a = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa, wb = sum(1 for v in a if v["pick"] == "A"), sum(1 for v in b if v["pick"] == "B")
    return wa, len(a), wb, len(b)


def main() -> None:
    print("【预注册】P1 真人-s1(9.00) vs 真人-s4(5.00) ⇒ 预测真人-s1 双侧全胜（判据 ≥10/12 且两侧>0）")
    print("【预注册】P2 R101-s2(6.67) vs 真人-s4(5.00) ⇒ 预测 R101 胜（判据 ≥9/12 且两侧>0）\n")

    doc = P.load()
    txt = {k: p.read_text(encoding="utf-8") for k, p in TEXTS.items()}
    for k in ("real1", "real4"):
        for rep in (0, 1):
            key = f"{k}|r{rep}"
            if P.get(doc, "AA_L185", key) is None:
                P.put(doc, "AA_L185", key, {"pick": P.letter(P.ask(f"{L}\n\n【A】\n{txt[k]}\n\n【B】\n{txt[k]}",
                                                                  cap=512, effort="none"))})
    aa = [v["pick"] for v in doc["data"].get("AA_L185", {}).values() if isinstance(v, dict)]
    print(f"A/A 抽查：A={aa.count('A')}/{len(aa)}")

    pairs = [(f"{pid}|r{rep}", txt[l], txt[r]) for pid, l, r in PAIRS for rep in range(3)]
    P.run(doc, "R185C", pairs, {"L": L}, "deepseek-flash", "左臂=预测胜者")

    for pid, l, r in PAIRS:
        wa, na, wb, nb = tally(doc, pid)
        tot = wa + wb
        print(f"{pid}（{l} vs {r}）: 左臂 @A {wa}/{na}、@B {wb}/{nb} ⇒ {tot}/{na + nb}")
    # 判据
    p1 = tally(doc, "P1")
    p2 = tally(doc, "P2")
    ok1 = p1[0] + p1[2] >= 10 and p1[0] > 0 and p1[2] > 0
    ok2 = p2[0] + p2[2] >= 9 and p2[0] > 0 and p2[2] > 0
    print(f"\nP1 判据（≥10/12 且两侧>0）：{'✅ 通过' if ok1 else '❌ 失败'}")
    print(f"P2 判据（≥9/12 且两侧>0）：{'✅ 通过' if ok2 else '❌ 失败/零翻'}")
    if not ok1:
        print("⇒ 「质量驱动」解释被推翻，§34.3 降为未验证假设。")
    elif ok2:
        print("⇒ 预注册成立：L 帧裁决方向可由绝对打分预测，「质量驱动」升级为预注册验证。")
    else:
        print("⇒ P1 成立但 P2 未达 ⇒ 质量驱动存在且有门槛（缺口 1.67 已接近下限）。")


if __name__ == "__main__":
    main()
