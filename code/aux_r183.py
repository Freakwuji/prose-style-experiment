# -*- coding: utf-8 -*-
"""辅助侧 R183：传递性检验——r145 vs R101（L 帧）。

已建立：R101 ≈ 真人（同批段零翻默认）；r145 在 s1/s2 上压真人 11/12。
若传递性成立，应有 **r145 > R101**。本轮直接测：
  p1 = r145-1 vs r101-s1；p2 = r145-2 vs r101-s2；各 2 序 × 3 重复 = 6 次，共 12 次 + AA 4 次。
  - r145 两侧都赢 ⇒ 传递性闭合，L 帧至少能给臂排出「r145 > R101 ≈ 真人」；
  - 零翻默认 ⇒ L 帧在臂之间也分不开，只能拿真人当参照轴。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r183.json"
L = P.FRAMES["L"]
TEXTS = {
    "q1": ROOT / "results/samples_r145/qwen38flash_1.md",
    "q2": ROOT / "results/samples_r145/qwen38flash_2.md",
    "r1": ROOT / "results/samples_r97/s1n12.md",
    "r2": ROOT / "results/samples_r97/s2n12.md",
}
PAIRS = [("p1", "q1", "r1"), ("p2", "q2", "r2")]


def tally(doc, pid: str) -> str:
    r = {k: v for k, v in doc["data"].get("R183C", {}).items() if isinstance(v, dict) and k.startswith(f"{pid}|")}
    a = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa, wb = sum(1 for v in a if v["pick"] == "A"), sum(1 for v in b if v["pick"] == "B")
    tag = "内容偏好（两侧一致）" if wa > 0 and wb > 0 else ("位置锁定/单侧" if (wa == 0) != (wb == 0) else "无信号")
    return f"r145 @A {wa}/{len(a)}、@B {wb}/{len(b)} ⇒ {wa + wb}/{len(a) + len(b)}  {tag}"


def main() -> None:
    doc = P.load()
    txt = {k: p.read_text(encoding="utf-8") for k, p in TEXTS.items()}
    for k in ("q1", "r1"):
        for rep in (0, 1):
            key = f"{k}|r{rep}"
            if P.get(doc, "AA_L183", key) is None:
                P.put(doc, "AA_L183", key, {"pick": P.letter(P.ask(f"{L}\n\n【A】\n{txt[k]}\n\n【B】\n{txt[k]}",
                                                                  cap=512, effort="none"))})
    aa = [v["pick"] for v in doc["data"].get("AA_L183", {}).values() if isinstance(v, dict)]
    print(f"A/A 抽查：A={aa.count('A')}/{len(aa)}")

    pairs = [(f"{pid}|r{rep}", txt[l], txt[r]) for pid, l, r in PAIRS for rep in range(3)]
    P.run(doc, "R183C", pairs, {"L": L}, "deepseek-flash", "左臂=qwen-r145 · 右臂=R101")
    tot_a = tot_b = tot_n = 0
    for pid, _, _ in PAIRS:
        print(f"{pid}: {tally(doc, pid)}")
    r = {k: v for k, v in doc["data"].get("R183C", {}).items() if isinstance(v, dict)}
    a = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    print(f"合计：r145 @A {sum(1 for v in a if v['pick'] == 'A')}/{len(a)}、"
          f"@B {sum(1 for v in b if v['pick'] == 'B')}/{len(b)}")


if __name__ == "__main__":
    main()
