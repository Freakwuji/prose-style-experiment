# -*- coding: utf-8 -*-
"""`plans/982l`：**真值删除盲区**（0 calls）——`qa_truthguard.py` 只拦**写盘**，不拦**删除**。

现状：删掉一份真值，守卫一句话都不会说，只能靠 ⓪a 事后发现；而 ⓪a 判「缺失」用的是**当前活文档引用**，
没人引用的真值被删掉就永远发现不了。

做法：留一份**入库清单快照**（文件相对路径 + sha1 + 字节数），另有一条只读审计：
  · 清单里有、磁盘上没了          ⇒ **删除**（唯一会判失败的一类）
  · 清单里有、内容哈希变了        ⇒ 修改（正常读数变化，**只报不判**，避免把日常变成假红）
  · 磁盘上有、清单里没有          ⇒ 新增（只报，快照更新是显式动作）

用法：
    python -X utf8 code/qa_truthindex.py --snapshot   # 显式更新快照（写 results/qa_truth_index.json）
    python -X utf8 code/qa_truthindex.py --audit      # 只读审计（exit 0 = 无删除；1 = 有删除）
    python -X utf8 code/qa_truthindex.py --list       # 看清单规模与最近变化
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
IDX = os.path.join(ROOT, "results", "qa_truth_index.json")
SCOPE = ["results"]


def sha1(p: str) -> str:
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tracked_json() -> list[str]:
    """入库（git ls-files）的 results/**.json —— 这些才是「新克隆也拿得到」的真值。"""
    r = subprocess.run(["git", "ls-files", "results"], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    out = []
    for line in (r.stdout or "").splitlines():
        p = line.strip()
        # 只收**顶层** results/*.json：这些是汇总真值；results/pool_n19/** 那三万多个逐篇 json
        # 体积大、且已被 ⓪b（稿件层）与 ⓪a（被引真值）覆盖，收进来只会把清单变成 4 MB 的怪兽。
        if p.lower().endswith(".json") and p.count("/") == 1:
            out.append(p)
    return sorted(out)


def snapshot() -> int:
    files = tracked_json()
    idx = {}
    for p in files:
        ap = os.path.join(ROOT, p)
        if os.path.exists(ap):
            idx[p] = dict(sha1=sha1(ap), size=os.path.getsize(ap))
    doc = dict(count=len(idx), scope="git ls-files results/*.json（顶层汇总真值）", items=idx)
    json.dump(doc, open(IDX, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    print("快照已写：%d 个入库真值 → %s" % (len(idx), os.path.relpath(IDX, ROOT)))
    return 0


def audit(verbose: bool = True) -> int:
    if not os.path.exists(IDX):
        print("快照不存在（先跑 --snapshot）；本轮审计跳过 ⇒ 视为**未覆盖**，不是通过")
        return 0
    old = json.load(open(IDX, encoding="utf-8"))["items"]
    gone, changed, added = [], [], []
    for p, meta in old.items():
        ap = os.path.join(ROOT, p)
        if not os.path.exists(ap):
            gone.append(p)
        elif sha1(ap) != meta["sha1"]:
            changed.append(p)
    for p in tracked_json():
        if p not in old:
            added.append(p)
    print("入库真值清单 %d 个：删除 %d ｜ 修改 %d ｜ 新增 %d" % (len(old), len(gone), len(changed), len(added)))
    for tag, lst in (("删除", gone), ("修改", changed), ("新增", added)):
        for p in lst[:8]:
            print("   [%s] %s" % (tag, p))
        if len(lst) > 8:
            print("   [%s] … 共 %d 个" % (tag, len(lst)))
    ok = not gone
    print("判据 V5（清单内真值 0 删除）：%s" % ("✅ 通过" if ok else "❌ 不通过（真值被删，须恢复或显式改快照）"))
    return 0 if ok else 1


def list_() -> int:
    if not os.path.exists(IDX):
        print("快照不存在")
        return 0
    doc = json.load(open(IDX, encoding="utf-8"))
    print("快照：%d 个入库真值（%s）" % (doc["count"], doc["scope"]))
    big = sorted(doc["items"].items(), key=lambda kv: -kv[1]["size"])[:5]
    for p, m in big:
        print("   %8d B  %s" % (m["size"], p))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", action="store_true")
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.snapshot:
        return snapshot()
    if a.list:
        return list_()
    return audit()


if __name__ == "__main__":
    raise SystemExit(main())
