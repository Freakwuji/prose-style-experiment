# -*- coding: utf-8 -*-
"""「压 Bc」对照装置 N15：在 N14 上追三条主语规则，只做病房/末班车两个高 Bc 场景。

为什么只改这两个场景：`plans/90` §4 的实测——末班车 Bc 中位 8.73、病房 7.3x，
而机房 5.07–5.15；低动作、内心戏多的场景才是无主小句的来源。

三条规则只盯「动作句的主语」，**刻意不碰 N14 已有的短句规则**（两句可能冲突：
「雨停了。」这种状态短句也是无主小句，但它是 N14 要求保留的节奏手段）。
因此本轮是「部分压制」实验，不是「清零」实验——读数按此解读。

用法：python -X utf8 code/make_prompts_bc15.py
输出：results/prompts_pool/s4n15.txt、s5n15.txt
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
POOL = ROOT / "results" / "prompts_pool"

BLOCK = """
【主语三条（这一轮的新毛病：无主小句太多）】

七、写动作的分句一律要有主体：谁做什么。不许「查了一遍，填了表，锁上门」这样一串没有主语的动词小句。
   错例：查了一遍管线，填了表，锁上门走了。
   对例：他把管线查了一遍，填完表，才锁上门。
   错例：摸黑进了屋，拧开灯，站住。
   对例：他摸黑进了屋，拧开灯，在门口站住。

八、一段里「动词开头」的分句最多两处；超出的必须补主语，或者并进前一句里。
   错例：拧开阀门，滴了两滴，又关上，拿笔记下。
   对例：他拧开阀门，看它滴了两滴，又关上，把数字记在本子上。

九、凡是写具体动作的段落，明确主体（他／她／我／值班员／老周这种）至少出现两次；
   不许整段都靠上下文默认主语。
"""


def main() -> int:
    for sc, name in (("4", "病房"), ("5", "末班车")):
        src = POOL / ("s%sn14.txt" % sc)
        if not src.exists():
            raise SystemExit("缺少 %s" % src)
        base = src.read_text(encoding="utf-8")
        if "主语三条" in base:
            raise SystemExit("%s 已含主语三条，拒绝重复追加" % src.name)
        out = base.rstrip() + "\n" + BLOCK
        dst = POOL / ("s%sn15.txt" % sc)
        dst.write_text(out, encoding="utf-8")
        sha = hashlib.sha256(out.encode("utf-8")).hexdigest()[:16]
        print("%-12s %4d 字  sha16 %s  （%s场景：%s）"
              % (dst.name, len(out), sha, sc, name))
    print("\n→ results/prompts_pool（N15 = N14 + 主语三条，仅 s4/s5）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
