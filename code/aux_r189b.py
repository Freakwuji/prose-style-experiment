# -*- coding: utf-8 -*-
"""辅助侧 R189b：复验「H 帧偏好刘慈欣胜过王晋康」，并查韩松是否始终零翻。

R189（窗口位置 IDX=5，AA 3/4）：
  刘 vs 何 → A 位锁、零翻
  刘 vs 王 → **6/6 双侧**、刘胜
  刘 vs 韩 → A 位锁、零翻
单个窗口可能偶然，本轮换 IDX=40 复验 刘 vs 王（6 次）与 刘 vs 韩（6 次）。
  - 王：若再现 6/6 ⇒ 合计 12/12，H 帧确在人类作者间有偏好；
  - 韩：若出现翻默认 ⇒ 上一轮零翻是窗口偶发，H 帧对人类文本并非饱和。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_r160 import CJK  # noqa: E402

P.STORE = ROOT / "results" / "aux_r189.json"
H = P.FRAMES["H"]
SRC = {
    "刘": ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt",
    "王": ROOT / "作品" / "_H带外部" / "王晋康",
    "韩": ROOT / "作品" / "韩松",
}
WIN, IDX = 800, 40


def read_any(p: Path) -> str:
    for enc in ("utf-8", "gbk", "gb18030"):
        try:
            t = p.read_text(encoding=enc)
            if len(CJK.findall(t)) > 100:
                return t
        except Exception:
            continue
    return p.read_text(encoding="utf-8", errors="ignore")


def stream(a: str) -> str:
    files = sorted(SRC[a].rglob("*.txt")) if SRC[a].is_dir() else [SRC[a]]
    return "".join("".join(p for p in re.split(r"\n+", read_any(f)) if p.strip()) for f in files)


def main() -> None:
    win = {a: stream(a)[IDX * WIN:(IDX + 1) * WIN] for a in SRC}
    for a, w in win.items():
        print(f"{a}: {len(w)} 字符（汉字 {len(CJK.findall(w))}）")
    doc = P.load()
    pairs = [(f"{a}2|r{rep}", win["刘"], win[a]) for a in ("王", "韩") for rep in range(3)]
    P.run(doc, "R189H", pairs, {"H": H}, "deepseek-flash", "左臂=刘慈欣窗口(第二位置)")
    for a in ("王", "韩"):
        r = {k: v for k, v in doc["data"].get("R189H", {}).items() if isinstance(v, dict) and k.startswith(f"{a}2|")}
        x = [v for v in r.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
        b = [v for v in r.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
        wa, wb = sum(1 for v in x if v["pick"] == "A"), sum(1 for v in b if v["pick"] == "B")
        kind = "内容偏好" if wa > 0 and wb > 0 else ("A位锁·无信息" if wb == 0 else "偏置")
        print(f"刘 vs {a}（窗口2）: @A {wa}/{len(x)}、@B {wb}/{len(b)} ⇒ {wa + wb}/{len(x) + len(b)}  {kind}")


if __name__ == "__main__":
    main()
