# -*- coding: utf-8 -*-
"""辅助侧 R165：L 帧「无差别」在另外两篇真人文本上是否复现。

R164 的 50% 只用了 r6 的 s1/s2。若换 s3/s4 也能得到 ≈50%，则「L 帧看不出 R101 与真人的差别」
不再是两篇材料的偶然；若 s3/s4 明显偏离 50%，说明材料依赖，§19 的结论要收窄。

设计：L 帧，R101 s1/s2 分别对 r6 s3、s4，2 组 × 2 序 × 3 重复 = 12 次调用。
判读：与 R164 的 8/16 合并看；同时报两侧是否对称（对称=真无差别，不对称=位置效应残留）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r165.json"
L = P.FRAMES["L"]
PAIRS = {
    "q1": (ROOT / "results/samples_r97/s1n12.md", ROOT / "evals/blind/r6/src/s3.txt"),
    "q2": (ROOT / "results/samples_r97/s2n12.md", ROOT / "evals/blind/r6/src/s4.txt"),
}


def main() -> None:
    doc = P.load()
    pairs = []
    for name, (a, b) in PAIRS.items():
        x = a.read_text(encoding="utf-8")
        for rep in range(3):
            pairs.append((f"{name}|r{rep}", x, b.read_text(encoding="utf-8")))
    P.run(doc, "R165C", pairs, {"L": L}, "deepseek-flash", "左臂=R101")
    rows = {k: v for k, v in doc["data"].get("R165C", {}).items() if isinstance(v, dict)}
    ab = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa = sum(1 for v in ab if v["pick"] == "A")
    wb = sum(1 for v in ba if v["pick"] == "B")
    print(f"\nL 帧 R101 vs 真人 s3/s4：@A {wa}/{len(ab)}、@B {wb}/{len(ba)}"
          f"；合计 {wa + wb}/{len(ab) + len(ba)} = {(wa + wb) / max(len(ab) + len(ba), 1):.0%}")
    prev = {k: v for k, v in doc["data"].get("R164real", {}).items() if isinstance(v, dict)}
    pq = len(prev)
    pa = sum(1 for v in prev.values() if v.get("left_is_A") and v.get("pick") == "A")
    pb = sum(1 for v in prev.values() if not v.get("left_is_A") and v.get("pick") == "B")
    n2 = len(ab) + len(ba)
    print(f"与 R164（s1/s2）合并：{(pa + pb + wa + wb)}/{pq + n2} = "
          f"{(pa + pb + wa + wb) / max(pq + n2, 1):.0%}")


if __name__ == "__main__":
    main()
