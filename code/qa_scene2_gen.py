# -*- coding: utf-8 -*-
"""注入**第二道题**跑一批（`plans/408`/`409`）。**不改** `gen_pool_n19.py`。

只 monkeypatch 题干 `brief()`；骨架/配方/head/模型/温度与参照臂完全一致。
活动路由由 `qa_gen_activity._lock_activity()` 三重锁定。

用法：
  python -X utf8 code/qa_scene2_gen.py --scene 1 --n 40 --tag a_q2_s1_b --head v2
  python -X utf8 code/qa_scene2_gen.py --scene 4 --n 40 --tag a_q2_s4_b --head v1
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gen_pool_n19 as G          # noqa: E402
import qa_gen_activity as A       # noqa: E402

EIGHT = "dense,charhook,nobare,nb2,holdobj,zeroana,lema3,seam2"
HEADLINE = "写一段约 1200 字的中文科幻小说片段。一次成稿，不要先写草稿再改。"

# 每个场景的**第二道题**（同结构、同语域，人物与情境全换）
NEW = {
    1: ("深夜的深海观测站，值班的苏闵发现声呐记录里有一段信号在四小时里原样重复了十七次，"
        "老技术员陈铎调出十五年前的同类档案，说那批记录后来被判定为“设备自噪声”，两人一问一答。"),
    4: ("市养老院的走廊，八十七岁的退伍兵赵亭半夜睡不着，跟值夜的护工讲起一九六三年那场洪水里"
        "他把弟弟托给一条船的那晚，讲着讲着开始怀疑自己是不是记错了河的名字，护工拿来他的旧立功证书对证。"),
    2: ("废弃的水泥厂配料间，技术员许禾在拆卸停产前的控制柜，班长老葛隔一会儿就来催，"
        "她和一个学徒往里走，发现一路上的电机铭牌功率越来越大，最后见到一台比楼板还高的旧磨机。"),
    3: ("大雪夜的微波中继站，值班员罗晴发现七号铁塔一直在重复同一段四十年前的报码，"
        "巡线工老蒋抖着雪进门，说铁塔地基里埋过一台报废的交换机，两人为此争起来。"),
}


def brief2(scene: int) -> str:
    """与 G.brief 同构：首行 + 场景行。"""
    body = NEW.get(scene)
    if body is None:
        return G.brief.__wrapped__(scene) if hasattr(G.brief, "__wrapped__") else _orig(scene)
    return HEADLINE + "\n\n场景：" + body


_ORIG = G.brief


def _orig(scene: int) -> str:
    return _ORIG(scene)


def main() -> int:
    argv = sys.argv[1:]

    def opt(name, default):
        return argv[argv.index(name) + 1] if name in argv else default

    scene = opt("--scene", "1")
    n = opt("--n", "40")
    tag = opt("--tag", "a_q2_s%d_b" % int(scene))
    head = opt("--head", "v1")
    skel = opt("--skel", "state")

    A._lock_activity()                      # noqa: SLF001  三重锁：只走活动 key
    G.brief = brief2
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", skel, "--fill", EIGHT,
                "--n", str(n), "--scenes", str(scene), "--head", head, "--workers", "2"]
    print("第二道题已注入：scene=%s tag=%s n=%s head=%s" % (scene, tag, n, head))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
