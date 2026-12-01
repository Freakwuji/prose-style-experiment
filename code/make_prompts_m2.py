"""生成 M2 的 12 份提示词（A2 = A 逐字节；E = A + 叙事姿态式描述）。

A2 直接复制 results/prompts/S{1,2}-A1.txt，保证"只改文风块"这个唯一变量在 E vs A2 之间成立。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "results" / "prompts"

E_BLOCK = """
【文风】
像一个在场的人在记录，不替读者抒情。贴着沈机的感官走，只写他看见、听见、算到的；他的盘算可以露出来，
但不铺陈。别人的动机不解释，让动作、报价、器物自己说话。该交代的信息一句交代完，不回头补。
语气平，不感叹，不总结，不替谁下判断。
"""

items = []
for scene, sid in (("dialogue", "S1"), ("combat", "S2")):
    base = (P / f"{sid}-A1.txt").read_text(encoding="utf-8").rstrip("\n")
    for rep in (1, 2, 3):
        # A2：逐字节复制 A
        (P / f"{sid}-A2{rep}.txt").write_text(base + "\n", encoding="utf-8")
        items.append({"id": f"{sid}-A2{rep}", "scene": scene, "arm": "A2", "rep": rep,
                      "prompt_file": f"results/prompts/{sid}-A2{rep}.txt",
                      "sample_file": f"results/samples/{sid}-A2{rep}.md"})
        # E：任务部分不变，追加文风块
        (P / f"{sid}-E{rep}.txt").write_text(base + "\n" + E_BLOCK, encoding="utf-8")
        items.append({"id": f"{sid}-E{rep}", "scene": scene, "arm": "E", "rep": rep,
                      "prompt_file": f"results/prompts/{sid}-E{rep}.txt",
                      "sample_file": f"results/samples/{sid}-E{rep}.md"})

meta = {"created": "2026-11-27", "experiment": "M2", "arms": ["A2", "E"], "reps": [1, 2, 3],
        "note": "A2 与 A 逐字节相同（漂移对照）；E = A + 叙事姿态式文风描述（不点名任何被测量）",
        "items": items}
(ROOT / "results" / "meta_m2.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"写出 {len(items)} 份提示词")
for it in items:
    print(it["id"], len((ROOT / it["prompt_file"]).read_text(encoding="utf-8")))
