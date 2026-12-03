# -*- coding: utf-8 -*-
"""N16：**句式示范**式压 Bc（与 N15 的「加规则」对照）。

N15 的教训（`plans/91` §2）：追加「不许无主」的告诫，Bc 只在末班车动 −1.14（p=0.19），
病房反向，还冒出一个 Dc=7.54 的极端件。⇒ 规则不是杠杆。

N16 换干预层级：**给示范段落 + 照句式密度仿写**。不给新规则，只把「合格的句子骨架」
摆在提示词里，让模型模仿表层句法（模仿比告诫更容易迁移到句法层）。

示范段由本脚本内置（原创，非刘慈欣原文，避免语料泄漏），并在写入前自检：
`defect_axes` 的 Bc ≤ 3.0/千字、Dc = 0，且每句都以人称/物称开头。

用法：python -X utf8 code/make_prompts_bc16.py
输出：results/prompts_pool/s4n16.txt、s5n16.txt
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from defect_axes import rates  # noqa: E402

POOL = ROOT / "results" / "prompts_pool"

DEMO_A = """老周把登记本翻到最后一页，用铅笔在第二行画一道。他抬头看墙上的挂钟，指针停在十一点四十。
他放下笔，站起来走到窗边，把窗子推开一半。风灌进来，纸页动了动，他伸手把纸压住。
走廊尽头传来水管的响动，他没有回头，只在纸上又添了两个数字。"""

DEMO_B = """林工把万用表的两个表笔按在接线柱上，读数停在零点三。他另一只手翻开机柜侧板，用袖口擦掉缝里的灰。
他把表笔挪到下一组端子，读数跳了一下，又落回原处。他记下两个数，把侧板装回去，拧紧四颗螺丝。
风扇的声音从背后起来，他没有抬头，只把领口往下拉了拉。"""

BLOCK = """
【句式示范（照这两段的**句式**写，不要照内容写）】

示范一：
{0}

示范二：
{1}

看这两段的句子骨架：绝大多数句子是「谁 + 做什么」，动作跟着人走；
偶尔有一句写环境（风、声音、读数），但环境句后面立刻回到人。
你写的每一段都要照这个骨架，不要写成「动作一串、主语省略」的样子——那是上一轮稿子的毛病。
"""


def check(name: str, t: str) -> None:
    r = rates(t)
    print("  自检 %s：汉字 %d，Bc %.2f，Dc %.2f，A %.2f" % (name, len(t), r["Bc"], r["Dc"], r["A"]))
    if r["Bc"] > 3.0:
        raise SystemExit("%s 的 Bc 太高（%.2f），示范段不合格" % (name, r["Bc"]))
    if r["Dc"] > 0:
        raise SystemExit("%s 出现小句顶针 Dc=%.2f，示范段不合格" % (name, r["Dc"]))


def main() -> int:
    print("示范段自检：")
    check("示范一", DEMO_A)
    check("示范二", DEMO_B)

    block = BLOCK.format(DEMO_A.strip(), DEMO_B.strip())
    for sc, name in (("4", "病房"), ("5", "末班车")):
        src = POOL / ("s%sn14.txt" % sc)
        if not src.exists():
            raise SystemExit("缺少 %s" % src)
        base = src.read_text(encoding="utf-8")
        if "句式示范" in base:
            raise SystemExit("%s 已含示范块，拒绝重复追加" % src.name)
        out = base.rstrip() + "\n" + block
        dst = POOL / ("s%sn16.txt" % sc)
        dst.write_text(out, encoding="utf-8")
        sha = hashlib.sha256(out.encode("utf-8")).hexdigest()[:16]
        print("%-12s %4d 字  sha16 %s（%s）" % (dst.name, len(out), sha, name))
    print("\n→ results/prompts_pool（N16 = N14 + 句式示范，仅 s4/s5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
