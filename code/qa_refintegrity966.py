# -*- coding: utf-8 -*-
"""`plans/966`（**0 calls**）：**引用完整性闸门 V4**——把可复现链条的最后一环补上：

    文档说法 → ① 真值 JSON（`qa_truthintegrity964`，V2 ✅）→ ② 稿件底座（`qa_manuscript965`，V3 ✅）
             → ③ **算它们的代码**与**它们指向的文档**（本脚本）

两类缺口：
  ④ 被活文档引用的 `code/*.py`：必须**存在 + 已入库 + 与已提交一致**（否则复现命令在别人机器上跑不起来）；
  ⑤ 被活文档引用的 `plans/NNN`：必须**存在**（悬空引用＝结论指向一份不存在的预注册）。

用法：python -X utf8 code/qa_refintegrity966.py    （非 0 退出即失败）
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PRE = ("440-", "921-", "927-", "407-")
LOW = 950
PLANS = os.path.join(ROOT, "plans")
P_CODE = re.compile(r"code/([A-Za-z0-9_]+\.py)")
P_PLAN = re.compile(r"plans/(\d{3,4}[a-z]?)")


def git(*a):
    r = subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.stdout or ""


def live_docs():
    out = []
    for f in sorted(os.listdir(PLANS)):
        if not f.endswith(".md"):
            continue
        head = f.split("-", 1)[0]
        if f.startswith(PRE) or (head.isdigit() and int(head) >= LOW):
            out.append(os.path.join(PLANS, f))
    return out


docs = live_docs()
codes, plans = {}, {}
for p in docs:
    txt = open(p, encoding="utf-8-sig").read()
    for m in P_CODE.findall(txt):
        codes.setdefault(m, set()).add(os.path.basename(p)[:10])
    for m in P_PLAN.findall(txt):
        plans.setdefault(m, set()).add(os.path.basename(p)[:10])
tracked = set(x.strip().replace("\\", "/") for x in git("ls-files", "--", "code").splitlines() if x.strip())
dirty = set()
for ln in git("status", "--porcelain=v1", "--untracked-files=no", "--", "code").splitlines():
    if len(ln) > 4:
        dirty.add(ln[3:].strip().replace("\\", "/"))
have_plans = set()
for f in os.listdir(PLANS):
    m = re.match(r"(\d{3,4}[a-z]?)-", f)
    if m:
        have_plans.add(m.group(1))

print("=" * 96)
print("活文档 %d 份 ｜ 被引用 code 脚本 %d 个 ｜ 被引用 plans 编号 %d 个" % (len(docs), len(codes), len(plans)))

bad_code, untrk, dty = [], [], []
for f in sorted(codes):
    rp = "code/" + f
    if not os.path.exists(os.path.join(ROOT, rp)):
        bad_code.append((f, sorted(codes[f])))
    elif rp not in tracked:
        untrk.append((f, sorted(codes[f])))
    elif rp in dirty:
        dty.append((f, sorted(codes[f])))
print("\n④ 被引用的代码脚本：缺失 %d ｜ 未入库 %d ｜ 与已提交不一致 %d" % (len(bad_code), len(untrk), len(dty)))
for tag, lst in (("缺失", bad_code), ("未入库", untrk), ("脏", dty)):
    for f, w in lst:
        print("   [%s] %-40s 被引用于 %s" % (tag, f, w))

dang = sorted((p, sorted(plans[p])) for p in plans if p not in have_plans)
print("\n⑤ 被引用的 plans 编号：悬空（仓库里没有该编号的文件）%d" % len(dang))
for p, w in dang[:40]:
    print("   [悬空] plans/%s  被引用于 %s" % (p, w))
print("   （口径：只解析 `plans/NNN` 这一种写法；`plans/785`/`786` 这类省略写法抓不到，"
      "所以这里的计数是**下界**，不是全量）")

ok = not bad_code and not untrk and not dty and not dang
print("\n判据 V4（代码 0 缺失/0 未入库/0 不一致 且 plans 0 悬空）：%s" % ("✅ 通过" if ok else "❌ 不通过"))
sys.exit(0 if ok else 1)
