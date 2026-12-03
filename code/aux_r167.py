# -*- coding: utf-8 -*-
"""辅助侧 R167：H 帧在「两个真人文本」之间是否也一边倒？（H 帧到底测什么）

若 H 帧测的是「人味」，两个真人文本应当**同样像人写的**，判者只能给 50%（对称）。
若 H 帧在两个真人之间也一边倒，说明它测的是**风格偏好**而非人味——
这就能解释 §1 的 16/16：R101 并不是「更像人」，而是正好命中了 H 帧偏好的那种风格。

做法：真人 r6 的 s1 vs s3、s2 vs s4（都是人写的、都是刘慈欣原文），H 帧双向各 3 重复 = 12 次；
另测这 4 段的 H 帧 A/A 基线（4 次），以判断「翻默认」还是「默认占满」。
附带：把 N4-s2 也做绝对打分（3 次），补上 §20.3 的矛盾。
"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r167.json"
H = P.FRAMES["H"]
Q = "下面是一段中文小说片段。请打分：它有多像刘慈欣已发表作品的文风？0 到 10 分，只回答一个整数。"
SRC = {f"真人-s{i}": ROOT / f"evals/blind/r6/src/s{i}.txt" for i in (1, 2, 3, 4)}
PAIRS = {"h1": ("真人-s1", "真人-s3"), "h2": ("真人-s2", "真人-s4")}


def get_score(txt: str) -> int | None:
    m = re.search(r"(?:^|[^\d])(10|[0-9])(?![\d])", txt or "")
    return int(m.group(1)) if m else None


def main() -> None:
    doc = P.load()
    # A/A 基线（4 段）
    for name, p in SRC.items():
        t = p.read_text(encoding="utf-8")
        k = f"{name}|aa"
        if P.get(doc, "AA_H167", k) is None:
            P.put(doc, "AA_H167", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                            cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_H167", {}).values() if isinstance(v, dict)]
    print(f"H 帧 A/A（真人 4 段）：A={ps.count('A')}/{len(ps)}")

    # 真人 vs 真人
    pairs = []
    for name, (x, y) in PAIRS.items():
        a, b = SRC[x].read_text(encoding="utf-8"), SRC[y].read_text(encoding="utf-8")
        for rep in range(3):
            pairs.append((f"{name}|r{rep}", a, b))
    P.run(doc, "R167H", pairs, {"H": H}, "deepseek-flash", "左臂=真人 s1/s2")
    rows = {k: v for k, v in doc["data"].get("R167H", {}).items() if isinstance(v, dict)}
    ab = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    wa = sum(1 for v in ab if v["pick"] == "A")
    wb = sum(1 for v in ba if v["pick"] == "B")
    fl = sum(1 for v in ba if v["pick"] == "B")
    print(f"\n真人 vs 真人（H 帧）：左臂@A {wa}/{len(ab)}、@B {wb}/{len(ba)}"
          f"；左臂在 B 位翻默认 {fl}/{len(ba)} ⇒ "
          f"{'一边倒（H 帧测的是风格偏好）' if fl >= len(ba) * .83 or fl <= len(ba) * .17 else '接近 50%（H 帧对真人无偏好）'}")

    # N4-s2 绝对分
    n4 = ROOT / "results/eval_texts_h6/n4_s2.md"
    body = n4.read_text(encoding="utf-8")[:1800]
    for rep in range(3):
        k = f"N4-s2|r{rep}"
        if P.get(doc, "R166S2", k) is None:
            raw = P.ask(f"{Q}\n\n{body}", cap=600, effort="none")
            P.put(doc, "R166S2", k, {"raw": (raw or "").strip()[:60], "score": get_score(raw)})
    ss = [v.get("score") for v in doc["data"].get("R166S2", {}).values() if isinstance(v, dict)]
    ss = [s for s in ss if isinstance(s, int)]
    print(f"\nN4-s2 绝对分：{ss}  均值 {st.mean(ss) if ss else float('nan'):.2f}"
          f"（N4-s1 为 6.00、R101 两段为 5.33/6.67）")


if __name__ == "__main__":
    main()
