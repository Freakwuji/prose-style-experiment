# -*- coding: utf-8 -*-
"""第 21 条（五轮收尾）：量化指令的最终配方。

第 20 条的两个结论：
  1. 锚段反向。XB（指令+两段作者原文）顶针 0.103 比 XA（只有指令）0.059 更差，
     XC（只有锚段）最差 0.113。少样本把表层统计量带过来，改不了交界处的习惯。
  2. **我自己的设计错误**：XA 本该是第 19 条 VB 原样，我重写时漏了
     「十个分句里有七八个这样起头」这半句。结果代词起头 13.8%（VB 是 22.6%），
     顶针 0.059（VB 是 0.030）。
     → 漏掉之后反而证明：**起作用的是那半句能数得清的要求**。
     这与数字一轴的经验一致：可数的指令有效，形容词式指令无效。

所以本轮把「量化」当作主线，两臂 n=6 对 n=6，拿一个功效够的终值：
  YA 第 19 条 VB 原样恢复（量化代词连词起头 + 禁令），其余不提
  YB YA + 两条同样量化的追加要求（定语嵌套处数、每句分句数）

预注册判据：
  T1 顶针率 ≤ 0.03（作者 0.0107；迄今最好 0.030，即第 19 条 VB）
  T2 的串同带比 ≥ 0.85（作者 1.00；VB 0.74）
  T3 句长同带比 0.85–1.15（作者 1.00；VB 0.64）
  T4 不是X是Y ≤ 0.4
  T5 数字中位 1.11–4.43
  T6【主判据】T1–T3 同时达标数，取多者；两臂相同则判「量化追加无效」。
  T7 臂间差与组内 sd（n=6，功效高于前四轮）

不再设分支：这是五轮最后一轮，结果直接进总结。
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
OUT = ROOT / "results" / "prompts_reg15"

SCENES = {
    "b": "一个工程奇观，或一场灾难的物理过程。",
    "c": "一个人站在极大尺度上的独白，作为一部长篇小说的结尾。",
}

# 第 19 条 VB 的原文，一字不改（含那半句量化要求——第 20 条就是漏了它）
POS = ("分句和分句交界的地方，下一个分句用代词或连词起头——他、它、这、那、其，"
       "或者但、而、于是、所以、不过。十个分句里有七八个这样起头。")
BAN = "上一个分句末尾落在的那个名词，不要拿它当下一个分句的开头。"
BASE = "【分句交界处怎么开头】\n" + POS + "\n" + BAN + "\n\n"

# 追加的量化要求：都写成数得出来的形式
QUANT = ("【定语与句长】全段至少有八处，是把两层以上的修饰嵌着挂在一个名词前面"
         "（像「他很多年前见过的那种旧式的名字」）。\n"
         "整段平均每一句里放两到三个分句，不要一句一个短分句。\n\n")

COMMON = ("【定语】形容一个东西的时候，把两三层修饰嵌着挂到名词前面，"
          "不要拆成一串并列的短定语。\n\n"
          "【句式】不要写「不是……，是……」这种先否定再纠正的句式，一次都不要。")

NUM = "数字只在其中一处地方出现，那里给两三个确切的读数或尺寸，其余部分完全不给量值。"

HEAD = ("写一段约 1200 字的中文科幻小说片段。\n\n场景：{scene}\n\n"
        "【本段对量化的安排】\n{num}\n\n"
        "{common}\n\n"
        "{body}"
        "以上说的是数字、定语和分句怎么放，照这个感觉写就行。\n\n"
        "只写这一段正文，不要标题，不要任何解释、说明或创作意图的文字。")


def main() -> int:
    OUT.mkdir(exist_ok=True)
    meta = {}
    for arm in ("YA", "YB"):
        body = BASE if arm == "YA" else BASE + QUANT
        for sc, scene in SCENES.items():
            for rep in (1, 2, 3):
                stem = f"{arm.lower()}_{sc}{rep}"
                (OUT / f"{stem}.txt").write_text(
                    HEAD.format(scene=scene, num=NUM, common=COMMON, body=body),
                    encoding="utf-8")
                meta[stem] = {"arm": arm, "scene": sc, "rep": rep}
    (OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    print(f"生成 {len(meta)} 条 -> {OUT}")
    print(f"  构成 {dict(Counter(m['arm'] for m in meta.values()))}（每臂 6 份）")
    print("  判据 T1 顶针率≤0.03; T2 的串比≥0.85; T3 句长比0.85–1.15; "
          "T4 不是X是Y≤0.4; T5 数字1.11–4.43; T6 主判据=三轴同时达标数")
    return 0


if __name__ == "__main__":
    sys.exit(main())
