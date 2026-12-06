# -*- coding: utf-8 -*-
"""`plans/408`：注入**新题干**跑一批，检验人机分离是否题面无关。

做法：**不改** `gen_pool_n19.py`，只 monkeypatch 它的 `brief()`；
其余参数与参照臂 `a_p12_v2` 完全一致（skel=state、八条 fill、--head v2、同模型同温度）。
活动路由由 `qa_gen_activity._lock_activity()` 三重锁定。

用法：python -X utf8 code/qa_scene2_gen.py [--n 40] [--tag a_q2_s1_b]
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

# 新题干：同语域（科幻片段、两人一问一答），但**另一个人物/处境的题**
NEW = {
    1: ("深夜的深海观测站，值班的苏闵发现声呐记录里有一段信号在四小时里原样重复了十七次，"
        "老技术员陈铎调出十五年前的同类档案，说那批记录后来被判定为“设备自噪声”，两人一问一答。"),
}
NEW_OLD = {
    1: ("深夜的研究所机房，林砚盯着那块显示地球演化结果的屏幕，退休工程师周德海关掉了模型里的生命选项，"
        "黄色大陆随即变成一片干涸的沙地，他说蚂蚁搬空一座山要十亿年。两人一问一答。"),
}


def brief2(scene: int) -> str:
    """与 G.brief 同构：首行 + 场景行。"""
    body = NEW.get(scene) or NEW_OLD[scene]
    return HEADLINE + "\n\n场景：" + body


def main() -> int:
    argv = sys.argv[1:]
    n = "40"
    tag = "a_q2_s1_b"
    if "--n" in argv:
        n = argv[argv.index("--n") + 1]
    if "--tag" in argv:
        tag = argv[argv.index("--tag") + 1]

    A._lock_activity()                      # noqa: SLF001  三重锁：只走活动 key
    G.brief = brief2                        # 只替换题干，其余一律沿用
    sys.argv = ["gen_pool_n19.py", "--tag", tag, "--skel", "state", "--fill", EIGHT,
                "--n", n, "--scenes", "1", "--head", "v2", "--workers", "2"]
    print("新题干已注入；tag=%s n=%s" % (tag, n))
    print("路由检查：%s" % __import__("program_r53").route())
    return G.main()


if __name__ == "__main__":
    raise SystemExit(main())
