# -*- coding: utf-8 -*-
"""第 5 轮提示词：五档配比，修第 9 轮「档内形状」的错。

第 9 轮的诊断（results/samples_reg3，21 份）：
  T0 档 11/11 落在 0–2.77，但其中 10 份的密度**恰好为 0**。
  作者窗口里恰好为 0 的只占 20.4%，而 0–2.77 这一档整体占 50.0%、档内均值 1.03。
  即作者的「低档」是从 0 到 2.77 的**分布**，我们交成了一个 0 点。

所以第 5 轮把 T0 拆成两档，五档按作者窗口的真实占比配：
  Z0 完全无数字      目标 0        占比 20%（作者窗口恰为 0 的比例 20.4%）
  Z1 一两处读数      目标 ~1.7     占比 33%（第 7 轮实测此 brief 给 1.6–2.1）
  Z2 一处、两三个     目标 ~4.5     占比 20%
  Z3 两处、每处两三个  目标 ~9       占比 20%
  Z4 工程记录        目标 ~50      占比  7%（作者此档均值 27，但我们的样本历来偏高，故降权）

15 份 = 3 场景 × 5。

预注册判据：
  U1 整批中位落在 1.11–4.43（作者 2.77 的 ±60%）——第 9 轮为 0.77，未过。
  U2 密度恰为 0 的样本占比落在 10%–30%（作者 20.4%）——第 9 轮为 48%，未过。
  U3 Z1 中位落在 0.8–2.8，Z2 落在 2.8–6.4，Z3 落在 6.4–16.4。
  U4 无连带损伤：de_per1k 中位 ≥ 33（第 9 轮 31.46），句长中位 ≥ 21（第 9 轮 21.71）。
若 U1 过而 U2 不过，说明中位对形状不敏感，应以 U2 为主判据 —— 这一点在跑之前就写下来。
"""
import json
import sys
from pathlib import Path

ROOT = Path(r"D:\My World\Study\项目\文风")
RES = ROOT / "results"
OUT = RES / "prompts_reg5"

SCENES = {
    "a": "两个人正在争论一个技术方案，一个主张稳妥，一个主张冒险。争论要围绕具体的技术细节展开。",
    "b": "一个工程奇观，或一场灾难的物理过程。",
    "c": "一个人站在极大尺度上的独白，作为一部长篇小说的结尾。",
}

BRIEFS = {
    "Z0": "这一段里不出现任何具体数字。需要交代大小、快慢、远近、多少的时候，"
          "一律用「很快」「好几个」「比上次短」「一段路」这类不给量值的说法带过。",
    "Z1": "这一段的数字是零星的：全段只有一两处读数、一个尺寸或一个时间，"
          "多数地方仍然不给量值。",
    "Z2": "数字只在其中一处地方出现，那里给两三个确切的读数或尺寸，"
          "其余部分完全不给量值。",
    "Z3": "数字出现在两处不同的地方。每一处连着给两三个确切的读数或尺寸，"
          "其余部分完全不给量值。",
    "Z4": "这一段接近工程记录：读数、规格、换算接连出现，数字本身就是内容，"
          "人物的反应被压在数字后面。",
}

SCHEDULE = {
    "a": ["Z0", "Z1", "Z2", "Z3", "Z4"],
    "b": ["Z0", "Z1", "Z2", "Z3", "Z1"],
    "c": ["Z0", "Z1", "Z1", "Z2", "Z3"],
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
    from collections import Counter
    c = Counter(m["tag"] for m in meta.values())
    print(f"生成 {len(meta)} 条提示词 -> {OUT}")
    for sc in SCENES:
        print(f"  场景 {sc}: " + " ".join(meta[f'{sc}_v{i:02d}']['tag'] for i in range(1, 6)))
    print(f"\n合计 {dict(c)}")
    want = {"Z0": 20.4, "Z1": 33.0, "Z2": 20.0, "Z3": 20.0, "Z4": 6.6}
    for tag in ("Z0", "Z1", "Z2", "Z3", "Z4"):
        print(f"  {tag}: {c[tag]/len(meta):>5.1%}   目标 {want[tag]:>4.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
