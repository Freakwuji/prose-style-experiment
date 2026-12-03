# -*- coding: utf-8 -*-
"""辅助侧 R186：把 L 帧的质量分辨率阈值夹窄到 1.67–3.33 之间。

§35 已把下限夹在缺口 1.67–4.00（绝对分尺度）：4.00 有信号、1.67 零翻。
本轮再夹一次：
【预注册，运行前写定；判据按每对 6 次读数核算（R185 的教训）】
  P3：真人-s1 (9.00) vs 真人-s3 (5.67)，缺口 3.33 ⇒ 预测**真人-s1 胜**，
      判据：≥5/6 且 @A>0 且 @B>0（双侧一致）。
  P4：真人-s3 (5.67) vs 真人-s4 (5.00)，缺口 0.67 ⇒ 预测**零翻默认（A 位锁）**，
      判据：@B == 0（无任何翻默认）。
  判读：P3 ✅ 且 P4 ✅ ⇒ 阈值夹到 **1.67–3.33**；P3 ❌ ⇒ 阈值上移到 3.33–4.00；P4 ❌（有翻默认）⇒ 阈值下移到 0.67–1.67。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r186.json"
L = P.FRAMES["L"]
TEXTS = {f"s{i}": ROOT / f"evals/blind/r6/src/s{i}.txt" for i in (1, 3, 4)}
PAIRS = [("P3", "s1", "s3"), ("P4", "s3", "s4")]   # 左臂=预测胜者（P4 无预测胜者，左臂=s3）


def tally(doc, pid: str) -> tuple:
    r = {k: v for k, v in doc["data"].get("R186C", {}).items() if isinstance(v, dict) and k.startswith(f"{pid}|")}
    a = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    return sum(1 for v in a if v["pick"] == "A"), len(a), sum(1 for v in b if v["pick"] == "B"), len(b)


def main() -> None:
    print("【预注册·判据按每对 6 次核算】")
    print("  P3 真人-s1(9.00) vs 真人-s3(5.67) 缺口 3.33 ⇒ 预测真人-s1 胜，判据 ≥5/6 且 @A>0 且 @B>0")
    print("  P4 真人-s3(5.67) vs 真人-s4(5.00) 缺口 0.67 ⇒ 预测零翻默认，判据 @B == 0\n")

    doc = P.load()
    txt = {k: p.read_text(encoding="utf-8") for k, p in TEXTS.items()}
    for k in ("s1", "s3"):
        for rep in (0, 1):
            key = f"{k}|r{rep}"
            if P.get(doc, "AA_L186", key) is None:
                P.put(doc, "AA_L186", key, {"pick": P.letter(P.ask(f"{L}\n\n【A】\n{txt[k]}\n\n【B】\n{txt[k]}",
                                                                  cap=512, effort="none"))})
    aa = [v["pick"] for v in doc["data"].get("AA_L186", {}).values() if isinstance(v, dict)]
    print(f"A/A 抽查：A={aa.count('A')}/{len(aa)}")

    pairs = [(f"{pid}|r{rep}", txt[l], txt[r]) for pid, l, r in PAIRS for rep in range(3)]
    P.run(doc, "R186C", pairs, {"L": L}, "deepseek-flash", "左臂=预测胜者/P4 左臂=s3")
    for pid, l, r in PAIRS:
        wa, na, wb, nb = tally(doc, pid)
        print(f"{pid}（{l} vs {r}）: 左臂 @A {wa}/{na}、@B {wb}/{nb} ⇒ {wa + wb}/{na + nb}")

    p3, p4 = tally(doc, "P3"), tally(doc, "P4")
    ok3 = p3[0] + p3[2] >= 5 and p3[0] > 0 and p3[2] > 0
    ok4 = p4[2] == 0
    print(f"\nP3 判据（≥5/6 且两侧>0）：{'✅ 通过' if ok3 else '❌ 失败'}")
    print(f"P4 判据（@B == 0，零翻默认）：{'✅ 通过' if ok4 else '❌ 失败（有翻默认）'}")
    if ok3 and ok4:
        print("⇒ 阈值夹到 **1.67–3.33**（绝对分尺度）。")
    elif not ok3:
        print("⇒ 阈值上移到 3.33–4.00。")
    else:
        print("⇒ 阈值下移到 0.67–1.67。")


if __name__ == "__main__":
    main()
