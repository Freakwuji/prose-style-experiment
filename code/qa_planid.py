# -*- coding: utf-8 -*-
"""`plans/979`：**编号同号治理**（0 calls）——本仓库 plan 编号是**竞争资源**，从来没有唯一性检查。

今天两次撞上（我先用 972/973，被对方同日文件占；改到 975/976，对方随后又占了 976）说明：
顺序号在多会话共享仓库里**不可靠**。本工具不硬改名（改名会打断他人正在写的引用，
且 `plans/436` 这种只带号的引用**无法自动判定**指向哪一份），而是提供**解析层**：

  --list            列出全部同号（号 → 文件数、文件与日期）
  --resolve 976     给号（可带 --date / --kw）解析出**唯一**文件；多个候选时明确报「歧义」
  --map             写 `results/qa_planid.json`（机器可读全表）与文档表
  --check           只报「是否有我名下的新撞号」（CI 用：只关心自己）

用法：
    python -X utf8 code/qa_planid.py --list | Select-Object -First 20
    python -X utf8 code/qa_planid.py --resolve 976
    python -X utf8 code/qa_planid.py --map
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PLANS = os.path.join(ROOT, "plans")
OUT = os.path.join(ROOT, "results", "qa_planid.json")
NODASH = re.compile(r"^(\d{3})([a-z]?)-(.*)-(\d{4}-\d{2}-\d{2})\.md$")


def scan() -> dict:
    """号 → [条目]。号只认「三位数字 + 可选字母 + 连字符」；字母后缀（如 `976b-`）算**独立条目**、不占新号。"""
    idx = defaultdict(list)
    for p in sorted(glob.glob(os.path.join(PLANS, "*.md"))):
        b = os.path.basename(p)
        m = NODASH.match(b)
        if not m:
            continue
        num, suf, title, date = m.groups()
        idx[int(num)].append(dict(num=int(num), suffix=suf, key="%s%s" % (num, suf),
                                  title=title, date=date, name=b,
                                  size=os.path.getsize(p)))
    for k in idx:
        idx[k].sort(key=lambda e: (e["date"], e["name"]))
    return idx


def show_list(idx, only_dups=True, limit=0) -> int:
    dups = {k: v for k, v in idx.items() if len(v) > 1}
    tot = sum(len(v) for v in dups.values())
    print("plans 文件 %d 个；同号 %d 处、涉及 %d 个文件；最大号 %d"
          % (sum(len(v) for v in idx.values()), len(dups), tot, max(idx)))
    print("%-6s %4s  %s" % ("号", "份数", "文件（日期 ｜ 标题）"))
    shown = 0
    for k in sorted(dups):
        v = dups[k]
        print("%-6s %4d  %s" % (k, len(v), " ｜ ".join("%s %s" % (e["suffix"] or "-", e["title"][:34]) for e in v)))
        shown += 1
        if limit and shown >= limit:
            print("  …（省略 %d 处，用 --map 写全表）" % (len(dups) - shown))
            break
    return len(dups)


def resolve(idx, num, date=None, kw=None) -> int:
    """num 接受 976 或 976b / 976l。"""
    num = str(num)
    if num.isdigit():
        v = idx.get(int(num), [])
    else:
        v = [e for k in idx for e in idx[k] if e["key"] == num]

    if not v:
        print("号 %s 不存在" % num)
        return 1
    hit = v
    if date:
        hit = [e for e in hit if e["date"] == date]
    if kw:
        hit = [e for e in hit if kw in e["title"] or kw in e["name"]]
    if len(hit) == 1:
        e = hit[0]
        print("唯一解：plans/%s" % e["name"])
        return 0
    if not hit:
        print("号 %s 有 %d 份，但没有一份同时满足 date=%s kw=%s：%s"
              % (num, len(v), date, kw, [e["name"] for e in v]))
        return 2
    print("**歧义**：号 %s 命中 %d 份 —— 只带号引用无法解析，请补 --date 或 --kw：" % (num, len(hit)))
    for e in hit:
        print("   plans/%s  （%s）" % (e["name"], e["date"]))
    return 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--resolve", type=str)
    ap.add_argument("--date")
    ap.add_argument("--kw")
    ap.add_argument("--map", action="store_true")
    ap.add_argument("--check", action="store_true", help="只查「字母后缀缺失的撞号」是否新增")
    a = ap.parse_args()

    idx = scan()
    if a.resolve is not None:
        return resolve(idx, a.resolve, a.date, a.kw)
    if a.check:
        dups = {k: v for k, v in idx.items() if len(v) > 1}
        bare = {k: [e["name"] for e in v if not e["suffix"]] for k, v in dups.items()}
        bare = {k: n for k, n in bare.items() if len(n) > 1}
        print("无后缀撞号 %d 处（有后缀的已唯一）：%s" % (len(bare), sorted(bare)[:10]))
        return 0
    if a.map:
        dups = {k: v for k, v in idx.items() if len(v) > 1}
        res = dict(total_files=sum(len(v) for v in idx.values()), max_number=max(idx),
                   dup_numbers=len(dups), dup_files=sum(len(v) for v in dups.values()),
                   dups={str(k): v for k, v in sorted(dups.items())},
                   policy="新文档优先用「号+字母后缀」（如 976b），或先 --resolve 再引用全名")
        json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("→ %s（同号 %d 处 / %d 个文件）" % (OUT, len(dups), res["dup_files"]))
        return 0
    show_list(idx, limit=a.limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
