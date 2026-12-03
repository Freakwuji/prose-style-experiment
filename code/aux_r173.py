# -*- coding: utf-8 -*-
"""辅助侧 R173：对话占比是不是那条分歧轴？（真人内部自然实验）

线索（R172）：在人评已标注的 6 篇上，`dialogue_ratio` 按人评顺序**严格单调**且差距极大
  真人 44.8% > R101 13.7% > N4 0.0%（另两项 sent_cv、para_n 也单调但只有 1.1 倍，视为弱线索）。
而判者 H 帧恰恰偏爱 R101（低对话）。若判者的轴是「对话越少越好」，而人评偏好对话多的文本，
**这就能解释 §1 的反向**。

检验（不造任何新文本）：在刘慈欣语料里按对话占比取最高 3 与最低 3 个 800 字窗口（都是同一位真人作者），
H 帧双向各 2 重复 = 12 次；另测这 6 段 A/A 基线（6 次）。
  - 若低对话窗口在 B 位翻默认 ⇒ 判者的轴是「少对话」，与本案反向解释自洽；
  - 若无偏好 ⇒ 对话占比只是人评的伙伴变量，不是判者的轴。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from aux_r160 import CJK  # noqa: E402

P.STORE = ROOT / "results" / "aux_r173.json"
H = P.FRAMES["H"]
CACHE = ROOT / "results" / "aux_r173_windows.json"
DIALOG = re.compile(r"“[^”]{2,}”")


def dr(t: str) -> float:
    return len(CJK.findall("".join(DIALOG.findall(t)))) / max(len(CJK.findall(t)), 1)


def pool() -> list[dict]:
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    src = ROOT / "作品" / "刘慈欣小说全合集-50篇短中长.txt"
    text = src.read_text(encoding="utf-8", errors="replace")
    rows = []
    for para in re.split(r"\n+", text):
        if len(CJK.findall(para)) < 800:
            continue
        for i in range(0, len(para) - 800, 400):
            seg = para[i:i + 800]
            if len(CJK.findall(seg)) >= 700:
                rows.append({"text": seg, "dr": dr(seg)})
    rows.sort(key=lambda r: -r["dr"])
    CACHE.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return rows


def main() -> None:
    rows = pool()
    hi, lo = rows[:3], rows[-3:][::-1]
    print(f"候选 {len(rows)} 个。高对话 3 个：{[round(r['dr'], 2) for r in hi]}  低对话 3 个：{[round(r['dr'], 2) for r in lo]}")
    for r in hi:
        print(f"  高 {r['dr']:.2f} {r['text'][:26]}…")
    for r in lo:
        print(f"  低 {r['dr']:.2f} {r['text'][:26]}…")

    doc = P.load()
    for i in range(3):
        for side, t in (("hi", hi[i]["text"]), ("lo", lo[i]["text"])):
            k = f"w{i}|{side}"
            if P.get(doc, "AA_H173", k) is None:
                P.put(doc, "AA_H173", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                                cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_H173", {}).values() if isinstance(v, dict)]
    print(f"\nAA 基线：A={ps.count('A')}/{len(ps)} = {ps.count('A') / max(len(ps), 1):.0%}")

    pairs = []
    for i in range(3):
        for rep in range(2):
            pairs.append((f"w{i}|r{rep}", hi[i]["text"], lo[i]["text"]))   # 左臂=高对话
    P.run(doc, "R173C", pairs, {"H": H}, "deepseek-flash", "左臂=高对话窗口")
    r2 = {k: v for k, v in doc["data"].get("R173C", {}).items() if isinstance(v, dict)}
    ab = [v for v in r2.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in r2.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    f_hi = sum(1 for v in ba if v["pick"] == "B")    # 高对话在 B 位翻默认
    f_lo = sum(1 for v in ab if v["pick"] == "B")    # 低对话在 B 位翻默认
    print(f"\n【关键读数】高对话窗口在 B 位翻默认 {f_hi}/{len(ba)}；低对话窗口在 B 位翻默认 {f_lo}/{len(ab)}")


if __name__ == "__main__":
    main()
