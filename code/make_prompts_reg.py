# -*- coding: utf-8 -*-
"""第 7 轮（语域抽样）的提示词生成器。

与 docs/gen_prompt_bon.md 的差异，必须记为新实验、不可与 bon 批混算：
  1) **删掉场景 B 的「要具体到数字与尺度」**。这句是本项目数字滥用的直接来源：
     60/60 份样本数字密度超过作者，平均 6.4 倍。场景只负责「发生什么」，
     量化程度一律交给语域 brief 管。
  2) 每份样本追加一条**定性**语域 brief。全提示词不含任何数值目标
     （不写「3 个数字」「1.5/千字」这类），否则模型会把它当成计数任务。
  3) 语域由 results/quota_plan.json 抽定，三场景各 8 份。

brief 按「密度从低到高」的档序取，不按 plan 里的名字取 ——
plan 的 registers 列表里 L0 因参照池分位为 0 被跳过，直接按名字索引会串档。
"""
import json
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
RES = ROOT / "results"
OUT = RES / "prompts_reg1"

SCENES = {
    "a": "两个人正在争论一个技术方案，一个主张稳妥，一个主张冒险。争论要围绕具体的技术细节展开。",
    # 场景 B 原句「要具体到数字与尺度」已删，见文件头
    "b": "一个工程奇观，或一场灾难的物理过程。",
    "c": "一个人站在极大尺度上的独白，作为一部长篇小说的结尾。",
}

# 按档序（低→高）取，不按名字取
TIERS = [
    "这一段几乎不出现具体数字。人物的注意力落在感受、动作、彼此的反应上；"
    "需要交代大小、快慢、远近、多少的时候，用「很快」「好几个」「比上次短」"
    "这类不给量值的说法带过。",

    "这一段的数字是零星的：全段只有一两处读数、一个尺寸或一个时间，"
    "多数地方仍然不给量值。",

    "这一段里对设备、参数、数值的交代比较多，会有好几处读数或换算，"
    "人物的判断落在具体数字上。",

    "这一段接近工程记录：读数、规格、换算成串出现，数字本身就是内容，"
    "人物的反应被压在数字后面。",
]

HEAD = "写一段约 1200 字的中文科幻小说片段。\n\n场景：{scene}\n\n【本段对量化的态度】\n{brief}\n\n" \
       "以上说的是写作时对数字的处理方式，不是要你去数数字。照这个感觉写，" \
       "不要为凑数添数字，也不要刻意绕开。\n\n" \
       "只写这一段正文，不要标题，不要任何解释、说明或创作意图的文字。"


def tier_index(reg: dict) -> int:
    """按 lo 上界把 register 映射到档序。"""
    lo = reg["lo"]
    if lo <= 0.01:
        return 0
    if lo <= 2.78:
        return 1
    if lo <= 6.35:
        return 2
    return 3


def main() -> int:
    plan = json.loads((RES / "quota_plan.json").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    regs = plan["registers"]
    meta = {}
    for sc, picks in plan["scenes"].items():
        for i, name in enumerate(picks, start=1):
            reg = next(r for r in regs if r["name"] == name)
            ti = tier_index(reg)
            stem = f"{sc}_v{i:02d}"
            text = HEAD.format(scene=SCENES[sc], brief=TIERS[ti])
            (OUT / f"{stem}.txt").write_text(text, encoding="utf-8")
            meta[stem] = {"tier": ti, "register": name,
                          "target": [reg["lo"], reg["hi"]]}
    (OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    print(f"生成 {len(meta)} 条提示词 -> {OUT}")
    for sc in plan["scenes"]:
        ts = [meta[f"{sc}_v{i:02d}"]["tier"] for i in range(1, 9)]
        print(f"  场景 {sc}: 档序 {ts}")
    n_num = 0
    for p in OUT.glob("*.txt"):
        body = p.read_text(encoding="utf-8")
        if any(c.isdigit() for c in body.split("【")[1] if c.isdigit()):
            n_num += 1
    print(f"\n含阿拉伯数字的提示词: {n_num}/{len(meta)}（应只来自「约 1200 字」这一处说明）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
