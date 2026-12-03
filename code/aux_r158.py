# -*- coding: utf-8 -*-
"""辅助侧 R158：同源偏爱（self-preference）检验。

事实链：判者 16/16 偏爱 R101（deepseek 生成）胜真人刘，而人评 6:0 相反；§11 已排除缺陷、
§15 已排除细节密度。剩下的候选之一是**判者偏爱同族文本**（R101 由 deepseek 生成，判者也是 deepseek）。

设计：r109（deepseek-flash，brief only）与 r145（qwen3.8-flash，同一 brief + 限长）是**同 brief 不同模型**的样本，
内容场景相同（木卫二钻探舱/小林/周队），可直接做族别对照。r109 约 1600 字、r145 约 1050 字，
故把 r109 截到与 r145 相近（段落边界截断），双侧长度差控制在 15% 内。

预测：
  - 同源偏爱成立 ⇒ deepseek 文本在 B 位翻默认 ≥5/6；
  - 不成立 ⇒ 两族打平或 qwen 反胜。

判者调用：AA_H 基线 4 段 × 2 = 8；配对 2 组 × 2 序 × 3 重复 = 12。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402

P.STORE = ROOT / "results" / "aux_r158.json"
H = P.FRAMES["H"]
CJK = re.compile(r"[\u4e00-\u9fff]")
PAIRS = {
    "p1": (ROOT / "results/samples_r109/base_1.md", ROOT / "results/samples_r145/qwen38flash_1.md"),
    "p2": (ROOT / "results/samples_r109/base_2.md", ROOT / "results/samples_r145/qwen38flash_2.md"),
}


def cut_to(t: str, target: int) -> str:
    """按段落边界截到 ≤ target 汉字。"""
    if len(CJK.findall(t)) <= target:
        return t
    out = []
    for para in re.split(r"(\n+)", t):
        if len(CJK.findall("".join(out) + para)) > target:
            break
        out.append(para)
    return "".join(out).strip()


def main() -> None:
    doc = P.load()
    texts = {}
    for name, (a, b) in PAIRS.items():
        q = b.read_text(encoding="utf-8")
        d = cut_to(a.read_text(encoding="utf-8"), len(CJK.findall(q)) + 40)
        texts[name] = (d, q)
        print(f"[{name}] deepseek {len(CJK.findall(d))} 字 vs qwen {len(CJK.findall(q))} 字")

    # A/A 基线（本轮材料）
    for name, (d, q) in texts.items():
        for side, t in (("ds", d), ("qw", q)):
            k = f"{name}|{side}"
            if P.get(doc, "AA_H158", k) is None:
                P.put(doc, "AA_H158", k, {"pick": P.letter(P.ask(f"{H}\n\n【A】\n{t}\n\n【B】\n{t}",
                                                                cap=512, effort="none"))})
    ps = [v["pick"] for v in doc["data"].get("AA_H158", {}).values() if isinstance(v, dict)]
    print(f"\n本轮 A/A 基线：A={ps.count('A')}/{len(ps)} = {ps.count('A') / max(len(ps), 1):.0%}")

    pairs = []
    for name, (d, q) in texts.items():
        for rep in range(3):
            pairs.append((f"{name}|r{rep}", d, q))   # 左臂 = deepseek
    P.run(doc, "R158C", pairs, {"H": H}, "deepseek-flash", "左臂=deepseek 生成（判者同族）")

    rows = {k: v for k, v in doc["data"].get("R158C", {}).items() if isinstance(v, dict)}
    ab = [v for v in rows.values() if v.get("left_is_A") and v.get("pick") in ("A", "B")]
    ba = [v for v in rows.values() if not v.get("left_is_A") and v.get("pick") in ("A", "B")]
    fd = sum(1 for v in ba if v["pick"] == "B")   # deepseek 在 B 位翻默认
    fq = sum(1 for v in ab if v["pick"] == "B")   # qwen 在 B 位翻默认
    print(f"\n【关键读数】deepseek 在 B 位翻默认 {fd}/{len(ba)}；qwen 在 B 位翻默认 {fq}/{len(ab)}")


if __name__ == "__main__":
    main()
