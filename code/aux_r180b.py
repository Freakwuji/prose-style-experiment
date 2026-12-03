# -*- coding: utf-8 -*-
"""辅助侧 R180b：复验「qwen 臂在 L 帧上压过刘慈欣本人」（换第二份样本）。

R180 单样本读数（AA 4/4）：
  p1 真人-s1 vs r109-1 → 真人 6/6 胜（两侧一致）
  p2 真人-s2 vs r145-1 → **r145 6/6 胜真人**（两侧一致）
单文本可能是个案，故用第二份样本复验：真人 vs r145-2、真人 vs r109-2，各 2 序 × 3 重复 = 6 次，共 12 次。
  - 若 r145-2 同样压过真人 ⇒ L 帧偏好生成物不是个案，且 L 帧不能作「刘慈欣文风」的忠实代理；
  - 若打平 ⇒ R180-p2 是文本偶发。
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
    "r109b": ROOT / "results/samples_r109/base_2.md",
    "r145b": ROOT / "results/samples_r145/qwen38flash_2.md",
}
PAIRS = [("q1", "real1", "r109b"), ("q2", "real2", "r145b")]


def tally(doc, pid: str) -> str:
    r = {k: v for k, v in doc["data"].get("R180B", {}).items() if isinstance(v, dict) and k.startswith(f"{pid}|")}
    a = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa, wb = sum(1 for v in a if v["pick"] == "A"), sum(1 for v in b if v["pick"] == "B")
    tag = "内容偏好（两侧一致）" if wa > 0 and wb > 0 else ("位置锁定/单侧" if (wa == 0) != (wb == 0) else "无信号")
    return f"左臂 @A {wa}/{len(a)}、@B {wb}/{len(b)} ⇒ {wa + wb}/{len(a) + len(b)}  {tag}"


def main() -> None:
    doc = P.load()
    txt = {k: p.read_text(encoding="utf-8") for k, p in TEXTS.items()}
    pairs = [(f"{pid}|r{rep}", txt[l], txt[rr]) for pid, l, rr in PAIRS for rep in range(3)]
    P.run(doc, "R180B", pairs, {"L": L}, "deepseek-flash", "左臂=真人 · 右臂=生成臂第二样本")
    for pid, l, rr in PAIRS:
        print(f"{pid}（{l} vs {rr}）: {tally(doc, pid)}")


if __name__ == "__main__":
    main()
