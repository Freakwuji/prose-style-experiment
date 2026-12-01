"""生成 M3 的 15 份提示词（对话场景：A3 对照 / C2 新锚段 / D2 新锚段+契约）。

- A3：逐字节复制 S1-A1.txt（第三次同提示词生成，用于第二组漂移估计）
- C2：A3 + 【文风】锚段 v2（results/anchors_v2.json）
- D2：C2 + 与 D 臂逐字相同的 8 条契约
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "results" / "prompts"
ANCH = json.loads((ROOT / "results" / "anchors_v2.json").read_text(encoding="utf-8"))

HEAD = "【文风】\n按以下原文的语言组织方式写。只学它的句子长短、标点习惯、叙述距离，内容不要照搬。\n\n"
CONTRACT = """
在以上原文的基础上，遵守：
1. 句子长短要拉开：最长一句可到 60 字，最短可到 3 字。
2. 一段只做一件事。
3. 每条信息只汇报一次，不要用第二句解释第一句。
4. 允许留白：读者算得出来的，不写。
5. 禁止「不是 A，是 B」的句式。
6. 禁止在破折号后追加解释；破折号每千字不超过 3 处。
7. 禁止用一句话单独成段来制造停顿，每千字不超过 2 次。
8. 禁止以「他没有说话」这类总结句收尾。
"""
REPS = (1, 2, 3, 4, 5)

base = (P / "S1-A1.txt").read_text(encoding="utf-8").rstrip("\n")
assert "【文风】" not in base, "A 提示词里不应已有文风块"

items = []
for rep in REPS:
    variants = {
        "A3": base,
        "C2": base + "\n" + HEAD + ANCH["anchors_text"].rstrip("\n"),
        "D2": base + "\n" + HEAD + ANCH["anchors_text"].rstrip("\n") + "\n" + CONTRACT,
    }
    for arm, text in variants.items():
        f = P / f"S1-{arm}{rep}.txt"
        f.write_text(text + "\n", encoding="utf-8")
        items.append({"id": f"S1-{arm}{rep}", "scene": "dialogue", "arm": arm, "rep": rep,
                      "prompt_file": f"results/prompts/S1-{arm}{rep}.txt",
                      "sample_file": f"results/samples/S1-{arm}{rep}.md"})

meta = {"created": "2026-11-27", "experiment": "M3", "scene": "dialogue",
        "arms": ["A3", "C2", "D2"], "reps": list(REPS),
        "anchors": "results/anchors_v2.json", "anchors_chars": ANCH["anchors_chars"],
        "note": "A3 与 A 逐字节相同；C2 = A3 + 代表性对话锚段；D2 = C2 + 与 D 臂相同的 8 条契约",
        "items": items}
(ROOT / "results" / "meta_m3.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                                               encoding="utf-8")
print(f"写出 {len(items)} 份提示词")
for arm in ("A3", "C2", "D2"):
    f = P / f"S1-{arm}1.txt"
    print(f"  {arm}: {len(f.read_text(encoding='utf-8'))} chars")
