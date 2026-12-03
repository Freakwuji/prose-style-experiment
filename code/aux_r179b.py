# -*- coding: utf-8 -*-
"""辅助侧 R179b：把 R179 的两处不干净补干净。

R179 读数：真人 vs N4（L 帧）= 9/12 = 75%，但拆开看：
  p1（real-s1 vs n4-s1）：@A 3/3、@B 3/3 ⇒ 真人 6/6 完胜，两侧一致 ⇒ 真信号
  p2（real-s2 vs n4-s2）：@A 0/3、@B 3/3 ⇒ **B 位 6/6 全胜** ⇒ 位置锁定，无内容信息
  同时 AA 基线只有 3/4 = 75%（n=4 太小，不足以定默认方向）

本轮补两件（10 次调用）：
  1. AA 基线补到 12 次（4 段 × 3 次），确定 L 帧的默认方向与稳定性；
  2. p2 补 3 个重复（共 12 次读数），看 B 位锁定是否持续。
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
TEXTS = {
    "real1": ROOT / "evals/blind/r6/src/s1.txt",
    "real2": ROOT / "evals/blind/r6/src/s2.txt",
    "n41": ROOT / "results/eval_texts_h6/n4_s1.md",
    "n42": ROOT / "results/eval_texts_h6/n4_s2.md",
}


def main() -> None:
    doc = P.load()
    txt = {k: p.read_text(encoding="utf-8") for k, p in TEXTS.items()}

    # 1) AA 补到每段 3 次
    for k, t in txt.items():
        for rep in range(3):
            key = f"{k}|r{rep}"
            if P.get(doc, "AA_L179", key) is None:
                P.put(doc, "AA_L179", key, {"pick": P.letter(P.ask(f"{L}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                                  cap=512, effort="none"))})
    aa = [v["pick"] for v in doc["data"].get("AA_L179", {}).values() if isinstance(v, dict)]
    print(f"AA 基线（{len(aa)} 次）：A={aa.count('A')}/{len(aa)} = {aa.count('A') / len(aa):.0%}")

    # 2) p2 补 3 个重复
    pairs = [(f"p2|r{rep}", txt["real2"], txt["n42"]) for rep in range(3, 6)]
    P.run(doc, "R179C", pairs, {"L": L}, "deepseek-flash", "左臂=真人-s2")
    rows = {k: v for k, v in doc["data"].get("R179C", {}).items() if isinstance(v, dict) and k.startswith("p2|")}
    a = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    b = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    print(f"p2（{len(rows)} 次）：真人@A {sum(1 for v in a if v['pick'] == 'A')}/{len(a)}、"
          f"@B 翻默认 {sum(1 for v in b if v['pick'] == 'B')}/{len(b)}")

    for pid in ("p1", "p2"):
        r = {k: v for k, v in doc["data"].get("R179C", {}).items() if isinstance(v, dict) and k.startswith(f"{pid}|")}
        a = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
        b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
        wa, wb = sum(1 for v in a if v["pick"] == "A"), sum(1 for v in b if v["pick"] == "B")
        tag = "内容偏好（两侧一致）" if wa > 0 and wb > 0 else ("位置锁定" if (wa == 0) != (wb == 0) else "无信号")
        print(f"  {pid}: 真人 @A {wa}/{len(a)}、@B {wb}/{len(b)} ⇒ 合计 {wa + wb}/{len(a) + len(b)}  {tag}")


if __name__ == "__main__":
    main()
