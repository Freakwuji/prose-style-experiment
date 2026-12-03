# -*- coding: utf-8 -*-
"""辅助侧 R170：H 帧读的是文本还是排版？（词级完全相同的操纵）

H 帧是一条「风格偏好轴」但不知道轴在哪（§21）。最干净的探测是**词级完全相同**的操纵：
只动换行，不动一个字。
  变体1 merged：删掉所有换行，全文一段
  变体2 split ：每个句末（。！？）后加换行，一句一段
若判者对 `原版 vs merged` 或 `原版 vs split` 有一边倒偏好 ⇒ H 帧对**排版**敏感（它读的不是「人味」，是版式特征）；
若两边都 50%（各方向翻默认各半）⇒ 排版不是那条轴，可继续排除一项。

自检：去掉换行后两版必须**逐字相等**，否则标签写 VOID。
材料：真人 r6 s1、R101 s1（各 2 变体，2 序 × 2 重复 = 16 次）+ A/A 基线 4 段（4 次）。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r170.json"
H = P.FRAMES["H"]
SRC = {
    "real-s1": ROOT / "evals/blind/r6/src/s1.txt",
    "R101-s1": ROOT / "results/samples_r97/s1n12.md",
}


def variants(t: str) -> dict:
    flat = re.sub(r"\n+", "", t).strip()
    merged = flat
    sents = [s for s in re.split(r"(?<=[。！？])", flat) if s.strip()]
    split = "\n".join(sents)
    assert re.sub(r"\n+", "", merged) == re.sub(r"\n+", "", split), "换行归零后不一致 ⇒ 操纵不纯"
    return {"merged": merged, "split": split}


def main() -> None:
    doc = P.load()
    texts = {k: p.read_text(encoding="utf-8") for k, p in SRC.items()}
    print("自检：两变体去换行后逐字相等 ✅")
    for name, t in texts.items():
        v = variants(t)
        print(f"  {name}: 原文换行 {t.count(chr(10))} | merged {v['merged'].count(chr(10))} "
              f"| split {v['split'].count(chr(10))}")

    # A/A 基线（原文 + 两个变体）
    for name, t in texts.items():
        for tag, body in (("orig", t), ("merged", variants(t)["merged"]), ("split", variants(t)["split"])):
            k = f"{name}|{tag}"
            if P.get(doc, "AA_H170", k) is None:
                P.put(doc, "AA_H170", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{body}\n\n【B】\n{body}",
                                                                cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_H170", {}).values() if isinstance(v, dict)]
    print(f"\nA/A 基线（6 段实体）：A={ps.count('A')}/{len(ps)} = {ps.count('A') / max(len(ps), 1):.0%}")

    pairs = []
    for name, t in texts.items():
        v = variants(t)
        for tag in ("merged", "split"):
            for rep in range(2):
                pairs.append((f"{name}|{tag}|r{rep}", t, v[tag]))   # 左臂=原版
    P.run(doc, "R170C", pairs, {"H": H}, "deepseek-flash", "左臂=原版排版")

    for tag in ("merged", "split"):
        rows = {k: v for k, v in doc["data"].get("R170C", {}).items()
                if isinstance(v, dict) and f"|{tag}|" in k}
        ab = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
        ba = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
        wb = sum(1 for v in ba if v["pick"] == "B")   # 原版在 B 位翻默认
        wa = sum(1 for v in ab if v["pick"] == "A")
        print(f"原版 vs {tag:6s}：原版@A {wa}/{len(ab)}、@B {wb}/{len(ba)}"
              f"（B 位翻默认 = 判者偏爱原版；A 位失败 = 判者偏爱 {tag}）")


if __name__ == "__main__":
    main()
