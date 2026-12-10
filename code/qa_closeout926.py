# -*- coding: utf-8 -*-
"""`plans/926`：**收口核验**（0 calls，只读 + 一份 JSON 读数）。

对着新长期目标（`plans/912`）的四项产物逐条对账，外加五条纪律自查：

① 外部效度：9 格是否齐、MDE 是否逐格报
② 交付包：`qa_run912.py` 是否可 0 calls 复核、冻结块/ACK 校验是否可跑
③ 判官：能力上限与永久缺口是否落成 A 条
④ 主表：`plans/921` 与 `plans/440` 是否一致（编号、类型分布）
纪律：禁改文件是否被动过、未推送数、写范围、registry 完整性

用法：python -X utf8 code/qa_closeout926.py
"""
from __future__ import annotations

import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.getcwd()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
OUT = os.path.join(ROOT, "results", "qa_closeout926.json")
res = {"checks": [], "fail": 0}


def add(name, ok, detail):
    res["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
    if not ok:
        res["fail"] += 1
    print("%s %s — %s" % ("✅" if ok else "❌", name, detail))


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


# ---------- registry 完整性 ----------
reg = open("plans/440-可引用结论总表v1-2026-12-09.md", encoding="utf-8").read()
ids = [int(m) for m in re.findall(r"\| A(\d+) \|", reg)]
add("registry 无重复", len(ids) == len(set(ids)), "rows=%d uniq=%d" % (len(ids), len(set(ids))))
add("registry 无断号", set(range(1, max(ids) + 1)) == set(ids), "max=%d" % max(ids))
add("registry 无乱码", "\ufffd" not in reg, "U+FFFD 0 处")
ev = len([l for l in reg.split("\n") if re.match(r"^\| A\d+ \|", l) and "`" in l])
add("registry 每条有证据路径", ev == len(ids), "%d/%d" % (ev, len(ids)))

# ---------- ① 外部效度：9 格 ----------
tf = sh("python -X utf8 code/qa_twofactor.py --auto")
cells = re.findall(r"^(p\d m\d)\s+(\S+)\s+(\d+)\s+([\d.]+)".replace(" ", ""), tf, re.M)
cells = re.findall(r"^(p[123]m[123])\s+(\S+)\s+(\d+)\s+([\d.]+)", tf, re.M)
add("① 9 格齐", len(cells) == 9, "实测 %d 格：%s" % (len(cells), ",".join(c[0] for c in cells)))
add("① 逐格 MDE 已报", tf.count("MDE_density=") >= 9, "MDE_density 行 %d 条" % tf.count("MDE_density="))
add("① 两因素分解已产出", "平均材料极差" in tf, [l for l in tf.split("\n") if "平均材料极差" in l][:1])

# ---------- ② 交付包 ----------
add("② 一键入口存在", os.path.exists("code/qa_run912.py"), "code/qa_run912.py")
add("② 冻结块校验器存在", os.path.exists("code/qa_frozen.py"), "code/qa_frozen.py")
st = sh("python -X utf8 code/qa_run912.py --score-only --from-tag a_mat2_p3 --n 20 --tag a_close_selftest 2>&1")
m = re.search(r"∧\s+([\d.]+)%.*?→ results/qa_run912_a_close_selftest.json", st, re.S)
add("② 0 calls 复核可跑且读数不变", "90.0%" in st and "1.7697" in st,
    "∧ 90.0% / v8 1.7697 复现" if "90.0%" in st else st[-200:])

# ---------- ② 冻结块 ↔ 报告 ACK 配对 ----------
pre = []
for f in sorted(glob.glob("plans/9*.md")):
    t = open(f, encoding="utf-8").read()
    mm = re.search(r"<!--\s*FROZEN:\s*(\{.*?\})\s*-->", t, re.S)
    if mm and '"retro": false' in mm.group(1).replace(" ", "").replace('"retro":false', '"retro": false'):
        ack = sh('python -X utf8 code/qa_frozen.py --prereg "%s" --emit-ack 2>&1' % f)
        h = re.search(r"FROZEN-ACK:\s*([0-9a-f]+)", ack)
        if h:
            pre.append((f, h.group(1)))
miss = []
for f, h in pre:
    n = int(re.search(r"plans/(\d+)", f.replace("\\", "/")).group(1))
    cands = sorted(glob.glob("plans/%d-*.md" % (n + 1)) + glob.glob("plans/%d-*.md" % (n + 2)))
    # 报告也可能在更远的编号里（隔批合并），全量表补扫
    cands += [c for c in glob.glob("plans/9*.md") if c not in cands]
    hit = any(h in open(c, encoding="utf-8").read() for c in cands)
    if not hit:
        miss.append((f, h, [os.path.basename(c) for c in cands]))
add("② retro:false 预注册全部有 ACK 落进报告", not miss,
    "配对 %d 组，缺 ACK %d 组：%s" % (len(pre), len(miss), [x[0] for x in miss]))

# ---------- ③ 判官 ----------
need = {"A564": "已知答案", "A565": "不稳定", "A566": "能力上限", "A567": "永久缺口"}
have = {k: ("| %s |" % k) in reg for k in need}
add("③ 判官四条结论入表", all(have.values()), str(have))
add("③ 判官读数落盘", os.path.exists("results/qa_judge923.json"), "results/qa_judge923.json")

# ---------- ④ 主表一致性 ----------
mt = open(glob.glob("plans/921-*.md")[0], encoding="utf-8").read()
mids = set(re.findall(r"^\| \*\*(A\d+)\*\*", mt, re.M))
add("④ 主表编号都在 440 里", all(("| %s |" % i) in reg for i in mids), "主表 %d 行" % len(mids))
cnt = {k: mt.count("**%s** |" % k) for k in ("统计", "工程", "边界")}
add("④ 类型三分齐", all(v > 0 for v in cnt.values()), str(cnt))
noev = [l for l in mt.split("\n") if l.startswith("| **A") and "`" not in l]
add("④ 主表每行有证据", not noev, "缺证据 %d 行" % len(noev))

# ---------- ⑤ plans 编号同号留痕（**不阻断**） ----------
# 2026-12-20 我自己撞过一次号（972/973 与他人同日文件同号）才发现：本仓库 plan 编号**从来没有被检查过**，
# 106–480 段有大量历史同号。历史名不擅自动（属他人范围），这里只**计数留痕**，不判失败。
import glob as _g
from collections import Counter
nums = Counter()
for _f in _g.glob("plans/*.md"):
    _b = os.path.basename(_f)
    if len(_b) > 3 and _b[:3].isdigit() and _b[3] == "-":
        nums[int(_b[:3])] += 1
dups = sorted(n for n, c in nums.items() if c > 1)
add("⑤ plans 编号同号留痕（不阻断，只计数）", True,
    "同号 %d 处（最大号 %d）：%s" % (len(dups), max(nums) if nums else 0, dups[:12]))

# ---------- 纪律 ----------
FORB = ("code/gen_pool_n19.py", "code/band_twoside.py", "code/qq_", "results/qq_", "协作/")
log = sh('git log --since=2026-12-15 --name-only --pretty=format:').split("\n")
hits = sorted({l.strip() for l in log if l.strip() and any(f in l for f in FORB)})
add("纪律：禁改文件自 12-15 起未被触碰", not hits, "命中 %d 个：%s" % (len(hits), hits[:5]))
cnt_up = sh("git rev-list --count origin/main..HEAD").strip()
subs = [l.strip() for l in sh('git log --format="%h %s" origin/main..HEAD').split("\n") if l.strip()]
MY = ("code/qa_", "results/qa_", "plans/9", "plans/4")
mine_up = []
for line in subs:
    h = line.split()[0]
    files = sh("git show --name-only --pretty=format: %s" % h).split("\n")
    if any(any(f.strip().startswith(m) for m in MY) for f in files if f.strip()):
        mine_up.append(line)
add("纪律：本会话写入范围内无未推送提交", not mine_up,
    # 真值文件只存**稳定量**：判据（ok）与「属本会话范围的未推送提交」个数。
    # 不存 HEAD 与 commit 哈希列表——多会话共用这个仓库时，别人每提交一次、每推送一次，这两个数就变一次，
    # 于是 results/qa_closeout926.json 每 15 分钟被对方心跳改写成脏真值（2026-12-20 实测：一轮里记录到对方 3 个未推送）。
    # 完整明细改打到 stdout，供人看；真值只留可复现的那部分。
    "属本会话范围的未推送提交 %d 个（判据只看这一项；他人提交明细见终端输出）" % len(mine_up))
print("[明细] origin/main..HEAD = %s ｜ 未推送 %d 个（属他人 %d）：%s"
      % (cnt_up, len(subs), len(subs) - len(mine_up), [s[:28] for s in subs]))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "code"))
from qa_truthguard import save_json                        # A617 写前守卫：已入库真值不许静默覆写
save_json(OUT, res, force=True, tag="gate-rerun")
print("\n==== %d 项检查，失败 %d 项 → %s" % (len(res["checks"]), res["fail"], OUT))
sys.exit(1 if res["fail"] else 0)
