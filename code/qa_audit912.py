# -*- coding: utf-8 -*-
"""`plans/912` 流程复盘：仓库状态审计（只读）。
输出：规模、提交、写范围违规、预注册/结论配对、结论表完整性、可复现性线索。
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

ROOT = os.getcwd()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def sh(*args):
    r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return r.stdout


print("=" * 70)
print("一、规模")
print("=" * 70)
commits = sh("git", "log", "--oneline").strip().split("\n")
print("提交总数：%d；最近一条：%s" % (len(commits), commits[0][:60]))
plans = sorted(f for f in os.listdir("plans") if f.endswith(".md"))
nums = [int(m.group(1)) for f in plans if (m := re.match(r"(\d+)", f))]
print("plans 文档：%d 个（编号 %d–%d）" % (len(plans), min(nums), max(nums)))
qa_code = [f for f in os.listdir("code") if f.startswith("qa_") and f.endswith(".py")]
qa_res = [f for f in os.listdir("results") if f.startswith("qa_") and f.endswith(".json")]
print("code/qa_*.py：%d；results/qa_*.json：%d" % (len(qa_code), len(qa_res)))
pools = [d for d in os.listdir("results/pool_n19") if d.startswith("a_")]
print("机器稿件池 a_*：%d 个目录" % len(pools))
pool_pieces = sum(len([f for f in os.listdir(os.path.join("results/pool_n19", d))
                       if f.endswith(".md")]) for d in pools)
print("池内 .md 稿件：%d 篇" % pool_pieces)

print()
print("=" * 70)
print("二、写范围合规（历史提交里是否碰过禁区文件）")
print("=" * 70)
FORBID = ("code/gen_pool_n19.py", "code/band_twoside.py", "协作/")
touched = Counter()
for line in sh("git", "log", "--pretty=format:", "--name-only").split("\n"):
    f = line.strip()
    if not f:
        continue
    touched[f] += 1
bad = {f: c for f, c in touched.items() if f.startswith("code/qq_") or f.startswith("results/qq_")
       or any(f.startswith(x) for x in FORBID)}
print("禁区相关文件中被提交过的：")
for f, c in sorted(bad.items()):
    print("  %-40s %d 次" % (f, c))
if not bad:
    print("  （无）")
out_scope = [f for f in touched if not (f.startswith(("plans/", "code/qa_", "results/", "_agent/")))]
print("非声明范围的其它文件：%d 个（多为项目既有脚本）" % len(out_scope))

print()
print("=" * 70)
print("三、预注册 vs 结论（配对率）")
print("=" * 70)
prereg = [f for f in plans if "预注册" in f]
print("预注册文档：%d 个" % len(prereg))
for f in prereg:
    print("  -", f[:70])

print()
print("=" * 70)
print("四、结论表完整性")
print("=" * 70)
reg = open("plans/440-可引用结论总表v1-2026-12-09.md", encoding="utf-8").read()
ids = [int(m) for m in re.findall(r"^\| A(\d+) \|", reg, re.M)]
dup = [k for k, v in Counter(ids).items() if v > 1]
print("结论条数：%d；编号 %d–%d；重复编号：%s；乱码：%s" %
      (len(ids), min(ids), max(ids), dup or "无", "有" if "\ufffd" in reg else "无"))
gaps = [n for n in range(min(ids), max(ids) + 1) if n not in set(ids)]
print("编号空洞：%s" % (gaps or "无"))
# 每条是否带证据路径
rows = re.findall(r"^\| A(\d+) \|.*$", reg, re.M)
withsrc = [r for r in rows if "`" in r and ("plans/" in r or "results/" in r or "_agent/" in r)]
print("带证据路径的行：%d / %d（%.1f%%）" % (len(withsrc), len(rows), 100 * len(withsrc) / len(rows)))
withmde = [r for r in rows if ("MDE" in r or "CI" in r or "计数" in r or "p≈" in r or "p=" in r)]
print("带统计口径（MDE/CI/计数/p）的行：%d / %d（%.1f%%）" %
      (len(withmde), len(rows), 100 * len(withmde) / len(rows)))

print()
print("=" * 70)
print("五、结论引用的读数文件是否存在")
print("=" * 70)
refs = set(re.findall(r"(results/qa_[A-Za-z0-9_.\-]+\.json)", reg))
missing = sorted(r for r in refs if not os.path.exists(r))
print("结论表引用 results/qa_*.json：%d 个；缺失：%s" % (len(refs), missing or "无"))
prefs = set(re.findall(r"(plans/\d+)", reg))
missing_p = sorted(p for p in prefs if not any(f.startswith(os.path.basename(p) + "-")
                                              or f.startswith(os.path.basename(p) + ".")
                                              for f in plans))
print("结论表引用 plans/编号：%d 个；找不到对应文件：%s" % (len(prefs), missing_p or "无"))

print()
print("=" * 70)
print("六、calls 成本（从 journals 里抓）")
print("=" * 70)
tot = 0
per = []
for f in plans:
    s = open(os.path.join("plans", f), encoding="utf-8", errors="replace").read()
    m = re.findall(r"(\d+)\s*calls", s)
    if m:
        per.append((f[:40], max(int(x) for x in m)))
print("含 calls 计数的文档：%d 个" % len(per))
print("  单文档最大 calls：%s" % (max(per, key=lambda x: x[1]) if per else "—",))
