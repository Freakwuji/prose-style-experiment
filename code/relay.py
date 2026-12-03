# -*- coding: utf-8 -*-
"""会话接力板的读写工具（`协作/接力.md`）。

为什么要有它：两个 root 会话之间没有消息通道，接力只能靠文件 + git。
手工改 markdown 的状态字段会两边格式打架、也会漏改「进行中」，
所以把「看板 / 领取 / 完成 / 新建」做成四个命令，格式由本脚本统一。

格式（脚本维护，不要手改）：
    - [ ] T4 @lead 标题 | 触发: … | 验收: … | 写: … | 卡: …
    - [x] T0 @lead 标题 | 完成 2026-12-03 | 提交 abcd123

用法：
    python -X utf8 code/relay.py list [--who lead]
    python -X utf8 code/relay.py claim T4
    python -X utf8 code/relay.py done T4 --note "池报告已加三列" --commit 0eb8a3b
    python -X utf8 code/relay.py add "标题" --who s31 --trigger … --accept … --write …
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOARD = ROOT / "协作" / "接力.md"
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

H_PENDING = "### 待领取"
H_DOING = "### 进行中"
H_DONE = "### 已完成"
TASK = re.compile(r"^- \[[ x]\] (T\d+) @(\w+) (.+)$")


def load() -> list[str]:
    return BOARD.read_text(encoding="utf-8").split("\n")


def save(lines: list[str]) -> None:
    BOARD.write_text("\n".join(lines), encoding="utf-8")


def section(lines: list[str], head: str) -> tuple[int, int]:
    """返回 (标题行号, 段末行号)：段末 = 下一个 ### 或 ## 的上一行。"""
    try:
        i = lines.index(head)
    except ValueError:
        raise SystemExit("看板缺少段：%s" % head)
    j = i + 1
    while j < len(lines) and not lines[j].startswith("### ") and not lines[j].startswith("## "):
        j += 1
    return i, j


def tasks(lines: list[str], head: str) -> list[tuple[int, re.Match]]:
    i, j = section(lines, head)
    return [(k, m) for k in range(i + 1, j) if (m := TASK.match(lines[k]))]


def find(lines: list[str], tid: str) -> tuple[str, int, re.Match]:
    for head in (H_PENDING, H_DOING, H_DONE):
        for k, m in tasks(lines, head):
            if m.group(1) == tid:
                return head, k, m
    raise SystemExit("找不到任务 %s" % tid)


def who(line: str) -> str:
    m = TASK.match(line)
    return m.group(2) if m else ""


def insert(lines: list[str], head: str, line: str) -> None:
    i, j = section(lines, head)
    k = j - 1
    while k > i and not lines[k].strip():
        k -= 1
    lines.insert(k + 1, line)


def drop(lines: list[str], k: int) -> None:
    del lines[k]


def cmd_list(a) -> int:
    lines = load()
    hyd = []
    for head, tag in ((H_DOING, "进行中"), (H_PENDING, "待领取"), (H_DONE, "已完成")):
        for k, m in tasks(lines, head):
            hyd.append((tag, m.group(1), m.group(2), m.group(3)))
    print("看板：%s（共 %d 条）\n" % (BOARD.relative_to(ROOT), len(hyd)))
    for tag, tid, owner, rest in hyd:
        mark = "◀ 我" if a.who and owner == a.who else "   "
        print("%-6s %s %-3s @%-5s %s" % (tag, mark, tid, owner, rest[:150]))
    if a.who:
        mine = [h for h in hyd if h[2] == a.who and h[0] == "待领取"]
        doing = [h for h in hyd if h[2] == a.who and h[0] == "进行中"]
        print("\n指派给 %s：待领取 %d 条，进行中 %d 条" % (a.who, len(mine), len(doing)))
        for tag, tid, owner, rest in mine:
            trig = re.search(r"触发: ([^|]+)", rest)
            print("  → %s %s（触发: %s）" % (tid, rest.split("|")[0].strip(),
                                          trig.group(1).strip() if trig else "—"))
    return 0


def cmd_claim(a) -> int:
    lines = load()
    head, k, m = find(lines, a.tid)
    if head == H_DOING:
        print("%s 已在进行中（@%s），不重复领取" % (a.tid, m.group(2)))
        return 0
    if head == H_DONE:
        raise SystemExit("%s 已完成，不能领取" % a.tid)
    line = lines[k].replace("- [ ]", "- [ ]", 1)
    line = line + " | 领取: %s" % (a.who or m.group(2)) if "领取:" not in line else line
    drop(lines, k)
    insert(lines, H_DOING, line)
    save(lines)
    print("已领取 %s → 进行中（@%s）" % (a.tid, a.who or m.group(2)))
    return 0


def cmd_done(a) -> int:
    lines = load()
    head, k, m = find(lines, a.tid)
    if head == H_DONE:
        print("%s 已完成" % a.tid)
        return 0
    body = m.group(3)
    body = re.sub(r" \| 领取: [^|]+", "", body)
    tail = " | 完成 %s" % time.strftime("%Y-%m-%d %H:%M")
    if a.commit:
        tail += " | 提交 %s" % a.commit
    if a.note:
        tail += " | 备注: %s" % a.note
    drop(lines, k)
    insert(lines, H_DONE, "- [x] %s @%s %s%s" % (m.group(1), m.group(2), body, tail))
    save(lines)
    print("已完成 %s" % a.tid)
    return 0


def cmd_add(a) -> int:
    lines = load()
    nums = [int(m.group(1)[1:]) for head in (H_PENDING, H_DOING, H_DONE) for _, m in tasks(lines, head)]
    tid = "T%d" % (max(nums, default=0) + 1)
    parts = [a.title.strip()]
    for key, val in (("触发", a.trigger), ("验收", a.accept), ("写", a.write), ("卡", a.block)):
        if val:
            parts.append("%s: %s" % (key, val))
    line = "- [ ] %s @%s %s" % (tid, a.who, " | ".join(parts))
    insert(lines, H_PENDING, line)
    save(lines)
    print("已新建 %s @%s：%s" % (tid, a.who, a.title[:60]))
    return 0


def cmd_release(a) -> int:
    lines = load()
    head, k, m = find(lines, a.tid)
    if head != H_DOING:
        print("%s 不在进行中（%s），无需释放" % (a.tid, head.strip("# ")))
        return 0
    body = re.sub(r" \| 领取: [^|]+", "", m.group(3))
    drop(lines, k)
    insert(lines, H_PENDING, "- [ ] %s @%s %s" % (m.group(1), m.group(2), body))
    save(lines)
    print("已释放 %s → 待领取（@%s）" % (a.tid, m.group(2)))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list", help="看板")
    p.add_argument("--who", default="", help="只看这个会话的任务")
    p.set_defaults(fn=cmd_list)

    p = sub.add_parser("claim", help="领取")
    p.add_argument("tid")
    p.add_argument("--who", default="", help="领取人（默认按任务里的 @）")
    p.set_defaults(fn=cmd_claim)

    p = sub.add_parser("done", help="完成")
    p.add_argument("tid")
    p.add_argument("--note", default="")
    p.add_argument("--commit", default="")
    p.set_defaults(fn=cmd_done)

    p = sub.add_parser("release", help="放回待领取（接了做不了/条件未满足）")
    p.add_argument("tid")
    p.set_defaults(fn=cmd_release)

    p = sub.add_parser("add", help="新建")
    p.add_argument("title")
    p.add_argument("--who", required=True)
    p.add_argument("--trigger", default="")
    p.add_argument("--accept", default="")
    p.add_argument("--write", default="")
    p.add_argument("--block", default="")
    p.set_defaults(fn=cmd_add)

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
