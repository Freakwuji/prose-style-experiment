# -*- coding: utf-8 -*-
"""`plans/916`：**材料 × 题面 两因素实验**的素材库与生成入口。

与 `qa_matvar.py` 的区别：不是 3 个题面各 1 份素材，而是 **3 题面 × 3 素材 = 9 格**，
每格同一生成协议（SKEL 七拍 → HEAD 约 1200 汉字），便于做两因素分解。

用法：
  python -X utf8 code/qa_mat2mats.py --cell p1m2 --n 20 --tag a_m2_p1m2 --target 1200
（下一步用 `code/qa_run912.py --score-only --from-tag a_m2_p1m2 --n 20 --tag ...` 评分）
"""
from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_matvar as MV            # noqa: E402  (SKEL / HEAD / one)

POOL = os.path.join(ROOT, "results", "pool_n19")

# 三题面 × 三素材。同题面内：同一情绪/情境类型，换人换物换地点；**写死，生成前不得修改**。
CELLS = {
    # 题面 1：失去与克制（原格 = 旧书店·亡夫藏书）
    "p1m1": MV.PREMISES[1],
    "p1m2": """场景：深夜的当铺里，一个中年男人在当掉母亲留下的手表。他把它放在柜台上又拿回来，
第三次才推过去，最后还是收进了口袋。柜台后的人一句多余的话都没说。""",
    "p1m3": """场景：拆迁前的老宅，一个姐姐在清空妹妹的旧衣柜。她抽出一件毛衣贴在脸上，
又折好放回原处，最后只带走一只空衣架。楼下的搬家工人在催。""",
    # 题面 2：空掉的住处（原格 = 出租屋·绿萝）
    "p2m1": MV.PREMISES[2],
    "p2m2": """场景：退租的琴房，一个女孩回来取落下的乐谱。屋里只剩琴凳上的一圈压痕和墙上一块
晒不掉的浅色。她在地板上坐了很久，走时把椅子推回原位。""",
    "p2m3": """场景：单位宿舍清空的下午，一个男人来收最后一只铁皮盒子。床板翻起来了，窗台上
半盆枯了的薄荷还在。他把盒子塞回抽屉，又拉出来，最终塞进行李箱侧袋。""",
    # 题面 3：等结果（原格 = 医院走廊·母亲检查）
    "p3m1": MV.PREMISES[3],
    "p3m2": """场景：牙科诊所的候诊区，一个男人陪妻子等拔牙。妻子攥着挂号条睡着了，他一直
在看墙上那台没有声音的电视。护士念到别人的名字。""",
    "p3m3": """场景：殡仪馆的等候厅，一个儿子在等领取父亲的骨灰。他手里捏着一张写着编号的
单子，把它对折又展开。窗口里叫的是另一个号码。""",
}
ORDER = ["p1m1", "p1m2", "p1m3", "p2m1", "p2m2", "p2m3", "p3m1", "p3m2", "p3m3"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cell", required=True, choices=ORDER)
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--target", type=int, default=1200)
    ap.add_argument("--extra", default="")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()

    out = os.path.join(POOL, a.tag)
    os.makedirs(out, exist_ok=True)
    prem = CELLS[a.cell].strip()
    open(os.path.join(out, "_premise.md"), "w", encoding="utf-8").write(
        "[cell %s]\n%s\n" % (a.cell, prem))

    def work(k):
        f = os.path.join(out, "m%02d.md" % k)
        if os.path.exists(f) and os.path.getsize(f) > 200:
            return k, "skip"
        t = MV.one(prem, k, a.target, a.extra)
        open(f, "w", encoding="utf-8").write(t + "\n")
        return k, len(t)

    done = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(work, k) for k in range(1, a.n + 1)]
        for fu in as_completed(futs):
            k, info = fu.result()
            done += 1
            print("  %s m%02d %s  完成 %d/%d" % (a.cell, k, info, done, a.n), flush=True)
    print("→ %s  n=%d" % (out, a.n))


if __name__ == "__main__":
    main()
