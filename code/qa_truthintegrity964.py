# -*- coding: utf-8 -*-
"""`plans/964`（**0 calls**）：**真值文件完整性闸门**——凡被 `plans/440` / `plans/921` 引用的 `results/qa_*.json`，
必须 ①在磁盘上存在 ②与 HEAD 一致（未被后批覆盖、未被删）。

为什么需要：2026-12-18 心跳实测发现 `results/qa_resample.json` 已被**另一次批次**覆写成完全不同的实验
（committed `src=a_x3pg` → 工作树 `src=a_x2k2`），`qa_after_m7m8p.json` 的 `hits` 33 vs 已提交 59，
而被**删掉**的 `qa_matvar_p1.json` 正是 `plans/912` 引用的真值。根因是**生成脚本用不带 tag 的固定输出名**，
后批静默覆盖前批真值。`A609` 的闸门只在**当前** JSON 上找数字，挡不住「真值被换掉后文档数字仍能从别处撞上」。

用法：python -X utf8 code/qa_truthintegrity964.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PRE = ("440-", "921-", "927-", "407-")   # 结论表 / 主表 / 使用说明 / 交付报告
LOW = 950                                 # 加上 950 号以后的交付期文档
PAT = re.compile(r"qa_[A-Za-z0-9_]+\.json")
PLANS = os.path.join(ROOT, "plans")


def live_docs():
    """被扫描的「活文档」：结论表、主表、使用说明、交付报告，以及 ≥950 号的交付期文档。"""
    out = []
    for f in sorted(os.listdir(PLANS)):
        if not f.endswith(".md"):
            continue
        head = f.split("-", 1)[0]
        if f.startswith(PRE) or (head.isdigit() and int(head) >= LOW):
            out.append(os.path.join(PLANS, f))
    return out


cited, where = set(), {}
for p in live_docs():
    for m in PAT.findall(open(p, encoding="utf-8-sig").read()):
        cited.add(m)
        where.setdefault(m, []).append(os.path.basename(p)[:12])
print("活文档 %d 份（结论表/主表/使用说明/交付报告 + ≥%d 号）" % (len(live_docs()), LOW))
txt = subprocess.run(["git", "-C", ROOT, "status", "--porcelain=v1", "--untracked-files=no", "--", "results"],
                     capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
st = {}
for ln in txt.splitlines():
    if len(ln) > 4:
        st[os.path.basename(ln[3:].strip())] = ln[:2].strip()
tracked = set(os.path.basename(x.strip()) for x in subprocess.run(
    ["git", "-C", ROOT, "ls-files", "--", "results"], capture_output=True, text=True,
    encoding="utf-8", errors="replace").stdout.splitlines())

print("=" * 96)
print("真值文件完整性：被活文档引用的 results JSON 共 %d 个" % len(cited))
miss, untrk, dirty = [], [], []
for f in sorted(cited):
    p = os.path.join(ROOT, "results", f)
    exists = os.path.exists(p)
    flag = st.get(f, "")
    is_tr = f in tracked
    if not exists:
        miss.append(f)
    elif not is_tr:
        untrk.append(f)
    elif flag:
        dirty.append((f, flag))
    print("  %-4s %-44s 存在=%-5s 已入库=%-5s git=%s" %
          ("✅" if exists and is_tr and not flag else "❌", f, exists, is_tr, flag or "clean"))
print("-" * 96)
print("① 缺失（真值被删，引用失效）%d：%s" % (len(miss), miss or "无"))
print("② **未入库**（文件只在我这台机器上，新克隆仓库复现不出来）%d：%s"
      % (len(untrk), [(f, where[f]) for f in untrk] or "无"))
print("③ 已被后批覆盖（工作树 ≠ 已提交真值）%d：%s" % (len(dirty), dirty or "无"))
ok = not miss and not untrk and not dirty
print("\n判据 V2（0 缺失 且 0 未入库 且 0 覆盖）：%s" % ("✅ 通过" if ok else "❌ 不通过"))
print("⇒ 修法：①③ 先 `Copy-Item` 备份工作树版本到 `_agent/scratch/`，再 `git checkout -- <file>` 回到已提交真值；")
print("   ② 必须 `git add` 那个真值文件（被文档引用的东西不许留在未跟踪状态）；")
print("   长期修法：**生成脚本的输出名必须带 tag**，否则后批必然静默覆盖前批真值。")
sys.exit(0 if ok else 1)
