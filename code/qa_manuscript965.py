# -*- coding: utf-8 -*-
"""九格交付稿件的入库核对（0 calls）：`qa_table954.py` 取稿优先级实际选中的 540 个文件是否都在仓库里且与已提交一致。

同时报出「未入库但与交付无关」的稿件（全是 `_r2` 变体——`A607` 的净害臂，从不被引用）。
"""
from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
CELLS = ["a_mat2_p1", "a_m2_p1m2", "a_m2_p1m3", "a_mat2_p2", "a_m2_p2m2",
         "a_m2_p2m3", "a_mat2_p3", "a_m2_p3m2", "a_m2_p3m3"]
PRI = ["_r2c", "_r2d", "_lay"]


def git(*a):
    r = subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout or ""


# 注意路径口径：git 输出的是**仓库相对全路径** results/pool_n19/<格>/<文件>，比较键必须用同一个口径。
tracked = set(p.strip().replace("\\", "/") for p in git("ls-files", "--", "results/pool_n19").splitlines() if p.strip())
dirty = set()
for ln in git("status", "--porcelain=v1", "--untracked-files=no", "--", "results/pool_n19").splitlines():
    if len(ln) > 4:
        dirty.add(ln[3:].strip().replace("\\", "/"))

print("=" * 92)
used, picked_from = [], {}
for c in CELLS:
    d = os.path.join(ROOT, "results", "pool_n19", c)
    for i in range(1, 61):
        base = "m%02d.md" % i
        cand = [base[:-3] + s + ".md" for s in PRI] + [base]
        got = next((x for x in cand if os.path.exists(os.path.join(d, x))), None)
        if got is None:
            print("  ❌ %s 第 %d 号无稿可取" % (c, i))
            continue
        used.append("results/pool_n19/%s/%s" % (c, got))
        picked_from[got.split("_")[-1].split(".")[0] if "_" in got else "base"] = \
            picked_from.get(got.split("_")[-1].split(".")[0] if "_" in got else "base", 0) + 1
bad = [p for p in used if p not in tracked]
dty = [p for p in used if p in dirty]
print("交付实际取用的稿件 %d 个 ｜ 取用构成 %s" % (len(used), picked_from))
print("  其中未入库 %d %s ｜ 与已提交不一致 %d %s" % (len(bad), bad[:5], len(dty), dty[:5]))

allf, untr = [], []
for c in CELLS:
    d = os.path.join(ROOT, "results", "pool_n19", c)
    for f in sorted(os.listdir(d)):
        if f.endswith(".md"):
            p = "results/pool_n19/%s/%s" % (c, f)
            allf.append(p)
            if p not in tracked:
                untr.append(p)
suf = {}
for p in untr:
    suf[p[:-3].rsplit("_", 1)[-1]] = suf.get(p[:-3].rsplit("_", 1)[-1], 0) + 1
print("九格全部 md %d 个 ｜ 未入库 %d 个，后缀分布 %s" % (len(allf), len(untr), suf))
print("  ⇒ 未入库的全是 %s 变体（%s 的净害臂，**从不进交付与引用**）" %
      ("`_r2`" if set(suf) == {"r2"} else str(set(suf)), "`A607`/`A612`"))
ok = len(used) == 540 and not bad and not dty
print("\n判据 V3（540 个交付稿件全部已入库且与已提交一致）：%s" % ("✅ 通过" if ok else "❌ 不通过"))
sys.exit(0 if ok else 1)
