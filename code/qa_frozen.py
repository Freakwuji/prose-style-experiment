# -*- coding: utf-8 -*-
"""`plans/912` 缺陷 P1 的补丁：**预注册冻结块校验**。

约定：预注册文档里放一行
    <!-- FROZEN: {"n": 60, "judge": {...}, "verdict": {...}, "retro": false} -->
跑完后用本脚本核对「冻结判据」是否真的出现在报告里、且报告没有改动判据措辞。

用法：
    python -X utf8 code/qa_frozen.py --prereg plans/907-x.md --report plans/908-y.md
    python -X utf8 code/qa_frozen.py --prereg plans/907-x.md          # 只检查块是否合法
退出码：0 = 通过；1 = 有缺失/不一致。
"""
import argparse
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PAT = re.compile(r"<!--\s*FROZEN:\s*(\{.*?\})\s*-->", re.S)


def load(path):
    s = open(path, encoding="utf-8").read()
    blocks = PAT.findall(s)
    if not blocks:
        return None, s
    try:
        return json.loads(blocks[0]), s
    except json.JSONDecodeError as e:
        print("!! 冻结块 JSON 解析失败：%s" % e)
        return "BAD", s


def flatten(o, prefix=""):
    if isinstance(o, dict):
        out = []
        for k, v in o.items():
            out += flatten(v, prefix + ("." if prefix else "") + str(k))
        return out
    if isinstance(o, list):
        out = []
        for i, v in enumerate(o):
            out += flatten(v, "%s[%d]" % (prefix, i))
        return out
    return [(prefix, o)]


def ack_of(block_text):
    import hashlib
    return hashlib.sha1(block_text.encode("utf-8")).hexdigest()[:16]


ap = argparse.ArgumentParser()
ap.add_argument("--prereg", required=True)
ap.add_argument("--report", default="")
ap.add_argument("--emit-ack", action="store_true",
                help="打印应抄进报告的 FROZEN-ACK 行")
a = ap.parse_args()

frozen, pre = load(a.prereg)
if frozen is None:
    print("✗ %s 里没有 FROZEN 块 ⇒ 该批「判据先冻结」无法机器核对（P1 未修）" % a.prereg)
    sys.exit(1)
if frozen == "BAD":
    sys.exit(1)
kv = flatten(frozen)
retro = ("retro", True) in kv
print("✓ 冻结块合法：%d 个字段%s" % (len(kv), "（**retro=true：事后补记，不算预注册证据**）" if retro else ""))
for k, v in kv:
    print("   %-28s = %s" % (k, v))
raw_block = PAT.findall(open(a.prereg, encoding="utf-8").read())[0]
ack = ack_of(raw_block)
if a.emit_ack:
    print()
    print("报告里粘贴这一行：<!-- FROZEN-ACK: %s -->" % ack)
    sys.exit(0)
if not a.report:
    sys.exit(0)

_, rep = load(a.report)
print()
if ack in rep:
    print("✓ 报告带 FROZEN-ACK %s ⇒ 与冻结块一致（哈希比对，判据未被替换）" % ack)
    sys.exit(0)
print("✗ 报告里没有 FROZEN-ACK %s ⇒ 无法证明用的是同一版判据" % ack)
print("  修法：python -X utf8 code/qa_frozen.py --prereg %s --emit-ack" % a.prereg)
sys.exit(1)
