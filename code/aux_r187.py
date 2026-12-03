# -*- coding: utf-8 -*-
"""辅助侧 R187：H 帧是否也追踪段落质量？——与 L 帧在同一配对上的对照。

已知（零调用复算）：
  L 帧 真人-s1(9.00) vs 真人-s3(5.67)（缺口 3.33）→ R186 P3 = **6/6 双侧内容偏好**
  H 帧 同一对（R167 h1）                        → **@A 3/3、@B 0/3 = A 位锁、零翻**
本轮补测 H 帧在**更大缺口**（4.00：真人-s1 vs 真人-s4）上的表现，判 H 帧是否也有质量分辨率下限。

【预注册，运行前写定；判据按每对 6 次核算】
  预测：H 帧在缺口 4.00 上**仍为零翻默认**（@B == 0），因为 H 帧问的是「哪段更像人类作家写的」，
        两段都是人写的，它没有理由按质量排序。
  判据：@B == 0 ⇒ 预测成立（H 帧对质量不敏感，至少到缺口 4.0）；
        @B > 0 且 @A > 0 ⇒ 预测失败（H 帧在足够大缺口下也追踪质量）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r187.json"
H = P.FRAMES["H"]
TEXTS = {"s1": ROOT / "evals/blind/r6/src/s1.txt", "s4": ROOT / "evals/blind/r6/src/s4.txt"}


def main() -> None:
    print("【预注册】H 帧 真人-s1(9.00) vs 真人-s4(5.00) 缺口 4.00 ⇒ 预测零翻默认（@B == 0）\n")
    doc = P.load()
    txt = {k: p.read_text(encoding="utf-8") for k, p in TEXTS.items()}
    for k in ("s1", "s4"):
        for rep in (0, 1):
            key = f"{k}|r{rep}"
            if P.get(doc, "AA_H187", key) is None:
                P.put(doc, "AA_H187", key, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{txt[k]}\n\n【B】\n{txt[k]}",
                                                                  cap=512, effort="none"))})
    aa = [v["pick"] for v in doc["data"].get("AA_H187", {}).values() if isinstance(v, dict)]
    print(f"A/A 抽查：A={aa.count('A')}/{len(aa)}")

    pairs = [(f"h1|r{rep}", txt["s1"], txt["s4"]) for rep in range(3)]
    P.run(doc, "R187H", pairs, {"H": H}, "deepseek-flash", "左臂=真人-s1(高分)")
    r = {k: v for k, v in doc["data"].get("R187H", {}).items() if isinstance(v, dict) and k.startswith("h1|")}
    a = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa, wb = sum(1 for v in a if v["pick"] == "A"), sum(1 for v in b if v["pick"] == "B")
    print(f"h1（s1 vs s4）: 左臂 @A {wa}/{len(a)}、@B {wb}/{len(b)} ⇒ {wa + wb}/{len(a) + len(b)}")
    print(f"\n判据（@B == 0）：{'✅ 预测成立（H 帧对质量不敏感）' if wb == 0 else '❌ 预测失败（H 帧也追踪质量）'}")
    print(f"对照：同一缺口 4.00 上，L 帧是 6/6 双侧（R185 P1）。")


if __name__ == "__main__":
    main()
