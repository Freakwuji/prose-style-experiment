# -*- coding: utf-8 -*-
"""建池·第一步：5 场景 × 2 装置 = 10 套提示词（规则一字不改，只换「场景」段）。

为什么这么做：`plans/62` §6 与 `plans/65` §4 都指出「点抽一份不能代表装置」，
要做装置级结论必须**随机抽多份混进人评**。用户 2026-12-03 决定：生成 200+ 份
（不同场景 / 不同环境），网站每次打开随机抽 6–10 组。

设计要点：
- **装置不变**（N13 = N4 + 人评三条；N14 = N13 + 体例三条），只改场景 ⇒ 场景间差异
  不会被装置差异污染；
- 场景段是提示词里**唯一**描写「发生什么」的地方，规则段原样拷贝，保证同装置同口径；
- 不写任何指标数值（盲写前提，见 `plans/60`）。

用法：python -X utf8 code/make_prompts_pool.py
输出：results/prompts_pool/s{1..5}n{13,14}.txt + index.json（sha16）
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import make_prompts_r102 as P102  # noqa: E402
import make_prompts_r103 as P103  # noqa: E402

BASE = ROOT / "results" / "prompts_r25"
DST = ROOT / "results" / "prompts_pool"

# 五个场景：s1/s2 沿用已跑过的两套（有真人锚点可比），s3–s5 新增
SCENES = {
    1: ("深夜的研究所机房，林砚盯着那块显示地球演化结果的屏幕，退休工程师周德海关掉了模型里的"
        "生命选项，黄色大陆随即变成一片干涸的沙地，他说蚂蚁搬空一座山要十亿年。两人一问一答。"),
    2: None,   # 用 prompts_r25/s2n4.txt 自带的场景段
    3: ("暴雨夜的公路中继站，值班员陈默发现三号铁塔的信号一直在重复同一段三十年前的报文，"
        "巡线工老雷披着雨衣进门，说铁塔底下埋过一台没人认领的发射机，两人为此争起来。"),
    4: ("县医院七楼病房，退休教师方兰因肺部感染住院，夜里睡不着，跟陪床的女儿讲六十年前"
        "那场大旱里她哥哥失踪的那天，讲着讲着开始怀疑自己记错了年份，女儿翻出旧照片对证。"),
    5: ("末班绿皮车的硬座车厢，只剩两个人：一个抱着纸箱的中年男人，一个查票的年轻列车员。"
        "车在荒站临时停车，广播说前面线路要等一个小时，男人说箱子里装着父亲留下的东西，"
        "列车员问是什么，他不肯说。"),
}


def scenario_block(text: str) -> str:
    """把 base 里的「场景：…」整段换掉；其余规则原样保留。"""
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        if ln.startswith("场景："):
            return "\n".join(lines[:i] + ["场景：__SCENE__"] + lines[i + 1:])
    raise SystemExit("!! 提示词里没找到「场景：」行")


def main() -> int:
    DST.mkdir(parents=True, exist_ok=True)
    base1 = scenario_block((BASE / "s1n4.txt").read_text(encoding="utf-8"))
    base2 = scenario_block((BASE / "s2n4.txt").read_text(encoding="utf-8"))
    idx = {}
    for sc, desc in SCENES.items():
        base = base1 if desc else base2
        scene = desc if desc else "沿用 r25 场景二（见源文件）"
        if desc:
            tpl = base.replace("__SCENE__", scene)
        else:
            # s2 保留原场景段原文
            tpl = (BASE / "s2n4.txt").read_text(encoding="utf-8")
        for dev, add in ((13, P102.ADD), (14, P102.ADD + P103.ADD)):
            text = tpl.rstrip() + add
            name = "s%dn%d.txt" % (sc, dev)
            (DST / name).write_text(text, encoding="utf-8")
            idx[name] = {
                "scenario": sc, "device": "N%d" % dev, "chars": len(text),
                "sha16": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
            }
            print("%-12s %4d 字  %s" % (name, len(text), idx[name]["sha16"]))
    (DST / "index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    print("→ %s（%d 套）" % (DST.relative_to(ROOT), len(idx)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
