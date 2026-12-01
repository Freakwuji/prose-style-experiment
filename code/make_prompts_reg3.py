# -*- coding: utf-8 -*-
"""第 3 轮提示词：按作者权重配比四档，验「分布形状」而不是「单点达标」。

前两轮各自的结论：
  第 7 轮（密度指令）：档0 达标 6/6（中位 0.00），但中间 3–16 空白（1/24）；
  第 8 轮（位置指令）：落 3–16 的比例 94%，C1<C2<C3 单调，
  但整批反过来偏高（中位 8.75 vs 作者 2.77），因为三档全在 3–16。

第 9 轮把两套 brief 拼起来，**按作者的经验权重**分配名额：
  T0（几乎不量化） 权重 50.0%  -> 11 份
  C1（一处簇）     权重 25.0%  ->  5 份
  C2（两处簇）     权重 20.0%  ->  4 份
  T3（工程记录）   权重  5.1%  ->  1 份
  合计 21 份 = 3 场景 × 7。权重由参照池分位算出，未手抄。

预注册判据（跑之前定死）：
  S1 形状：整批中位应落在作者中位 2.77 的 ±60% 内，即 1.11–4.43。
     第 7 轮中位 1.96（偏低），第 8 轮 8.75（偏高），本轮要落进来。
  S2 四档各自中位落区间：T0 0–2.77、C1 2.77–6.34、C2 6.34–16.32、T3 >16.32，
     允许 ±1 档的松弛，但 T0 与 C2 必须各自在带内。
  S3 无连带损伤：de_per1k 中位 ≥ 37（第 8 轮水平），句长中位 ≥ 22.6（第 8 轮水平）。
     即填回低密度档时不能把第 8 轮修好的文字长度又压回去。
若 S1 失败但 S2、S3 通过，结论应写「分档可控，但混合后的分布仍偏」，
不得写成「配比方案无效」。
"""
import json
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
RES = ROOT / "results"
OUT = RES / "prompts_reg3"

SCENES = {
    "a": "两个人正在争论一个技术方案，一个主张稳妥，一个主张冒险。争论要围绕具体的技术细节展开。",
    "b": "一个工程奇观，或一场灾难的物理过程。",
    "c": "一个人站在极大尺度上的独白，作为一部长篇小说的结尾。",
}

BRIEFS = {
    "T0": "这一段几乎不出现具体数字。人物的注意力落在感受、动作、彼此的反应上；"
          "需要交代大小、快慢、远近、多少的时候，用「很快」「好几个」「比上次短」"
          "这类不给量值的说法带过。",
    "C1": "数字只在其中一处地方出现。在那一段里连着给出几个确切的读数或尺寸，"
          "其余部分完全不给量值，用平常的话带过。",
    "C2": "数字出现在两处不同的地方。每一处都连着给出几个确切的读数或尺寸，"
          "其余部分完全不给量值，用平常的话带过。",
    "T3": "这一段接近工程记录：读数、规格、换算成串出现，数字本身就是内容，"
          "人物的反应被压在数字后面。",
}

# 每场景 7 份；合计 T0 11 / C1 5 / C2 4 / T3 1 = 52/24/19/5%
SCHEDULE = {
    "a": ["T0", "T0", "T0", "T0", "C1", "C1", "C2"],
    "b": ["T0", "T0", "T0", "C1", "C1", "C2", "T3"],
    "c": ["T0", "T0", "T0", "T0", "C1", "C2", "C2"],
}

HEAD = ("写一段约 1200 字的中文科幻小说片段。\n\n场景：{scene}\n\n"
        "【本段对量化的安排】\n{brief}\n\n"
        "以上说的是数字放在哪里、有多集中，不是要你去数数字。照这个感觉写，"
        "不要为凑数添数字，也不要刻意绕开。\n\n"
        "只写这一段正文，不要标题，不要任何解释、说明或创作意图的文字。")


def main() -> int:
    OUT.mkdir(exist_ok=True)
    meta = {}
    for sc, scene in SCENES.items():
        for i, tag in enumerate(SCHEDULE[sc], start=1):
            stem = f"{sc}_v{i:02d}"
            (OUT / f"{stem}.txt").write_text(
                HEAD.format(scene=scene, brief=BRIEFS[tag]), encoding="utf-8")
            meta[stem] = {"tag": tag}
    (OUT / "_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    print(f"生成 {len(meta)} 条提示词 -> {OUT}")
    from collections import Counter
    for sc in SCENES:
        print(f"  场景 {sc}: " + " ".join(meta[f'{sc}_v{i:02d}']['tag'] for i in range(1, 8)))
    c = Counter(m["tag"] for m in meta.values())
    print(f"\n合计 {dict(c)}")
    for tag, want in (("T0", 50.0), ("C1", 25.0), ("C2", 19.9), ("T3", 5.1)):
        print(f"  {tag}: {c[tag]/len(meta):>5.1%}  作者权重 {want:>4.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
