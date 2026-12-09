# -*- coding: utf-8 -*-
"""`plans/903`：**"材料地板"到底是被禁词残留，还是未被禁词的替代？**
三题面 × 两剂量，逐词统计 24 词表里每个词的密度（成品口径），并拆成
  A) 已被禁的 TOP5 残留
  B) 未被禁的 18 词（v7 档）/ 未被禁的 1 词（v6 档：某些）
0 calls，纯后处理（复用 qa_matvar_eval 的管道）。
"""
import json
import os
import re
import sys

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import qa_adaptive as AD  # noqa: E402

AD.CAP[0] = 60
POOL = os.path.join(ROOT, "results", "pool_n19")
WORDS = ("仿佛 似乎 不禁 顿时 一丝 一抹 眼神 空气 沉默 忽然 微微 轻轻 缓缓 静静 终于 "
         "不由得 忍不住 那一刻 心里 宛如 犹如 仿若 某些 些许").split()
TOP5 = ("忽然", "微微", "轻轻", "仿佛", "空气")
LONG = ("仿佛", "似乎", "不禁", "顿时", "一丝", "一抹", "眼神", "空气", "沉默", "忽然",
        "微微", "轻轻", "缓缓", "静静", "终于", "不由得", "忍不住", "那一刻", "心里",
        "宛如", "犹如", "仿若")
ARMS = {"p1 5词": ("a_mat2_p1", 30), "p2 5词": ("a_mat2_p2", 20),
        "p3 5词": ("a_mat2_p3", 20), "p3 23词": ("a_mat2_p3f23", 20)}
out = {}
for tag, (d, n) in ARMS.items():
    dirp = os.path.join(POOL, d)
    tot_cjk, cnt = 0, {w: 0 for w in WORDS}
    for k in range(1, n + 1):
        f = os.path.join(dirp, "m%02d.md" % k)
        f2 = os.path.join(dirp, "m%02d_r2.md" % k)
        src = f2 if (os.path.exists(f2) and os.path.getsize(f2) > 100) else f
        if not os.path.exists(src):
            continue
        raw = open(src, encoding="utf-8-sig").read().strip()
        if not raw:
            continue
        t = AD.pipe(raw)
        tot_cjk += len(re.sub(r"[^\u4e00-\u9fff]", "", t))
        for w in WORDS:
            cnt[w] += t.count(w)
    dens = {w: 1000.0 * cnt[w] / tot_cjk for w in WORDS}
    banned = TOP5 if "5词" in tag else LONG
    res_banned = sum(dens[w] for w in banned)
    res_free = sum(dens[w] for w in WORDS if w not in banned)
    top = sorted(((round(v, 3), w) for w, v in dens.items() if v > 0), reverse=True)[:8]
    print("%-8s 总额 %.3f/千字 | 被禁词残留 %.3f | 未禁词 %.3f | 最大项：%s" %
          (tag, sum(dens.values()), res_banned, res_free,
           "、".join("%s%.3f" % (w, v) for v, w in top[:5])))
    out[tag] = dict(total=round(sum(dens.values()), 4), banned=round(res_banned, 4),
                    free=round(res_free, 4), per_word={w: round(v, 4) for w, v in dens.items()})
json.dump(out, open(os.path.join(ROOT, "results", "qa_matvar_floor.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("→ results/qa_matvar_floor.json")
