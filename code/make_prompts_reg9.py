# -*- coding: utf-8 -*-
"""第 15 条实验提示词：重复与堆砌（判据与依据见 plans/09-repetition-experiment.md）。

五臂 × 两场景 = 10 份。场景选 b（灾难）与 c（独白），
因为顶针在这两个场景最重（7.63 / 4.08，作者 0.62），场景 a 反而轻（2.16）。

臂：
  R0 基线   只给数字档，不加新指令 —— 用来验证本批与第 11 轮可比
  R1 禁顶针
  R2 禁「不是X是Y」
  R3 定语嵌套（本轮的真正猜想：句长问题在定语链，不在句子长度）
  R4 三合一

预注册判据见 plans/09 第七节。R0 若不复现基线（顶针 ~4.6、不是X是Y ~1.7），
本批与第 11 轮不可比，全部结论作废 —— 这条先写下。
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
OUT = ROOT / "results" / "prompts_reg9"

SCENES = {
    "b": "一个工程奇观，或一场灾难的物理过程。",
    "c": "一个人站在极大尺度上的独白，作为一部长篇小说的结尾。",
}

NUM = "数字只在其中一处地方出现，那里给两三个确切的读数或尺寸，其余部分完全不给量值。"

ARMS = {
    "R0": None,
    "R1": "不要用上一句的结尾词去开下一句。句子之间不要靠重复同一个字来连接，"
          "要接下去就换一种说法或换一个动作。",
    "R2": "不要写「不是……，是……」这种先否定、再纠正的句式，一次都不要。",
    "R3": "形容一个东西的时候，把两三层修饰嵌着挂到名词前面"
          "（像「他很多年前见过的那种旧式的名字」这种层层往里收的说法），"
          "不要拆成一串并列的短定语。",
    "R4": "不要用上一句的结尾词去开下一句，句子之间不要靠重复同一个字来连接。"
          "不要写「不是……，是……」这种先否定再纠正的句式，一次都不要。"
          "形容一个东西的时候，把两三层修饰嵌着挂到名词前面，"
          "不要拆成一串并列的短定语。",
}

HEAD = ("写一段约 1200 字的中文科幻小说片段。\n\n场景：{scene}\n\n"
        "【本段对量化的安排】\n{num}\n\n"
        "{extra}"
        "以上说的是数字和句式放在哪里，照这个感觉写就行。\n\n"
        "只写这一段正文，不要标题，不要任何解释、说明或创作意图的文字。")


def main() -> int:
    OUT.mkdir(exist_ok=True)
    meta = {}
    for arm, clause in ARMS.items():
        for sc, scene in SCENES.items():
            stem = f"{arm.lower()}_{sc}"
            extra = f"【本段不要出现的句式】\n{clause}\n\n" if clause else ""
            (OUT / f"{stem}.txt").write_text(
                HEAD.format(scene=scene, num=NUM, extra=extra), encoding="utf-8")
            meta[stem] = {"arm": arm, "scene": sc}
    (OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    print(f"生成 {len(meta)} 条 -> {OUT}")
    print(f"  构成 {dict(Counter(m['arm'] for m in meta.values()))}")
    print("  判据 Y1 顶针≤1.0; Y2 不是X是Y≤0.4; Y3 的串同带比 0.85–1.15; "
          "Y4 句长同带比 0.85–1.15; Y5 R0 复现基线; Y6 数字 1.11–4.43")
    return 0


if __name__ == "__main__":
    sys.exit(main())
