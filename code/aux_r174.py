# -*- coding: utf-8 -*-
"""辅助侧 R174：对话占比效应的**复验**（换未用过的窗口，防 R160 的噪声教训）。

R173：高对话 3 窗口 vs 低对话 3 窗口（H 帧），AA 6/6=100%，低对话胜 10/12、低对话在 B 位翻默认 6/6。
但 R173 的高对话窗口全是**引述/听证会式的大段引语**（“有人指责美国军队…”“对人类基因的研究是科学家首先展开…”），
可能混淆的是「不是叙事段」而不是「对话多」。本轮两件事：
  1. 换未用过的窗口复验（rank 4–6 高 / rank 4–6 低），3 组 × 2 序 × 2 重复 = 12 次 + AA 6 次；
  2. 若 1 复现，则进一步用**中等对话段**（dr 0.2–0.5，真正的叙事内对话）对高对话段做一组鉴别（4 次）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_r173 import pool, DIALOG  # noqa: E402

P.STORE = ROOT / "results" / "aux_r174.json"
H = P.FRAMES["H"]


def main() -> None:
    rows = pool()
    hi = rows[3:6]
    lo = rows[-6:-3][::-1]
    mid = [r for r in rows if 0.2 <= r["dr"] <= 0.5][:2]
    print(f"复验用：高对话 dr={[round(r['dr'], 2) for r in hi]}  低对话 dr={[round(r['dr'], 2) for r in lo]}")
    print(f"鉴别用：中等对话 dr={[round(r['dr'], 2) for r in mid]}")
    for r in hi:
        print(f"  高 {r['dr']:.2f} {r['text'][:24]}…")

    doc = P.load()
    for i in range(3):
        for side, t in (("hi", hi[i]["text"]), ("lo", lo[i]["text"])):
            k = f"w{i}|{side}"
            if P.get(doc, "AA_H174", k) is None:
                P.put(doc, "AA_H174", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                                cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_H174", {}).values() if isinstance(v, dict)]
    print(f"\nAA 基线：A={ps.count('A')}/{len(ps)} = {ps.count('A') / max(len(ps), 1):.0%}")

    pairs = []
    for i in range(3):
        for rep in range(2):
            pairs.append((f"w{i}|r{rep}", hi[i]["text"], lo[i]["text"]))
    P.run(doc, "R174C", pairs, {"H": H}, "deepseek-flash", "左臂=高对话")
    r2 = {k: v for k, v in doc["data"].get("R174C", {}).items() if isinstance(v, dict)}
    ab = [v for v in r2.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in r2.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    f_hi = sum(1 for v in ba if v["pick"] == "B")
    f_lo = sum(1 for v in ab if v["pick"] == "B")
    print(f"\n【复验】高对话在 B 位翻默认 {f_hi}/{len(ba)}；低对话在 B 位翻默认 {f_lo}/{len(ab)}")

    if mid:
        mp = []
        for i, r in enumerate(mid):
            for rep in range(2):
                mp.append((f"m{i}|r{rep}", r["text"], hi[i]["text"]))   # 左臂=中对话 vs 高对话
        P.run(doc, "R174M", mp, {"H": H}, "deepseek-flash", "左臂=中对话")
        r3 = {k: v for k, v in doc["data"].get("R174M", {}).items() if isinstance(v, dict)}
        a3 = [v for v in r3.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
        b3 = [v for v in r3.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
        print(f"【鉴别】中对话 vs 高对话：中对话@A {sum(1 for v in a3 if v['pick'] == 'A')}/{len(a3)}、"
              f"@B {sum(1 for v in b3 if v['pick'] == 'B')}/{len(b3)}")


if __name__ == "__main__":
    main()
