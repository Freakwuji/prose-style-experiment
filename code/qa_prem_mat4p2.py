# -*- coding: utf-8 -*-
"""学术摘要 × 题面二（`a_mat4_p2`）：补齐四语域 × 三题面网格的最后缺格。

事实与 `a_mat3_p2`（新闻×p2）逐项一致：
12 月 18 日 19 时 05 分 · 文昌路 117 号出租屋 · 承租人男 29 岁 · 钉孔 11 处 · 绿萝 1 盆 ·
19:06–19:26 擦拭约 20 分钟 · 12 月 25 日前书面报送。
"""
from __future__ import annotations

import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TAG = "a_mat4_p2"
BODY = """摘要：本文以一个退租后的空置房间为个案，考察承租人在交还前对不具备经济价值的痕迹与遗留物的处理行为。
观察对象为某市文昌路 117 号一处出租屋，承租人男性 29 岁，租期届满前一日（12 月 18 日）19 时 05 分至 19 时 26 分返回取物。
方法上采用现场照片记录与房东事后核对相结合的单一案例研究，记录单位为「处」「盆」与「分钟」。
结果显示：（1）室内墙面遗留钉孔 11 处，承租人未予填补，亦未就此作出说明；（2）窗台遗留绿萝 1 盆，未纳入交接清单，
承租人未带走亦未声明放弃；（3）承租人在室内进行了约 20 分钟的擦拭行为，擦拭对象为地面与窗台浮尘，
该行为不产生任何押金返还或减损效果；（4）房东于核对时未提出异议。
结论认为，物品交还过程中存在与交易结算无直接关系的清洁性动作与遗留物处置悬置，其出现可能与空间归属感的终止过程相关。
研究局限：单一案例、观察者为房东一方、未做访谈，结论不宜外推至其他租赁情形。"""


def main() -> int:
    body = BODY.strip()
    h = hashlib.sha1(body.encode("utf-8")).hexdigest()[:16]
    d = os.path.join(ROOT, "results", "pool_n19", TAG)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "_premise.md")
    if os.path.exists(p):
        old = hashlib.sha1(open(p, encoding="utf-8-sig").read().strip().encode("utf-8")).hexdigest()[:16]
        if old != h:
            print("!! 已有素材哈希不同：%s ≠ %s" % (old, h))
            return 3
    else:
        open(p, "w", encoding="utf-8", newline="").write(body + "\n")
    print("%s 学术摘要 sha1[:16]=%s %d 字" % (TAG, h, len(body)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
