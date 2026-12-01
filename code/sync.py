# -*- coding: utf-8 -*-
"""把当前实验状态同步到 GitHub（本项目的版本对照环节）。

用法：
    python code/sync.py -m "arm n4.5: 改段末收尾与环境进入" -t arm-n4.5
    python code/sync.py -m "retract: 撤回 F-04 已修" -t retract-f04
    python code/sync.py -m "docs: 补 README" --dry-run

只做三件事：add -A → commit → push（-t 时顺便打标签）。
它不替你判断该不该提交，也不会提交被 .gitignore 排除的内容。

为什么是 .py 而不是 .ps1：本机 PowerShell ExecutionPolicy = Restricted，
.ps1 一律拒绝执行；python 是这条流水线里唯一稳定的入口。

内置一条硬保护：若暂存区出现整本语料（作品/、data/、refs/、results/corpus_*.json），
直接中止并给出撤销命令。语料既超体积，也是未授权整本文本。
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

CORPUS_PREFIXES = ("作品/", "data/", "refs/")
CORPUS_PATTERNS = ("results/corpus_",)


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if check and r.returncode != 0:
        print(f"!! git {' '.join(args)} 失败：\n{r.stderr.strip()}", file=sys.stderr)
        raise SystemExit(1)
    return r


def repo_root() -> Path:
    r = git("rev-parse", "--show-toplevel", check=False)
    if r.returncode != 0 or not r.stdout.strip():
        print("!! 当前目录不在 git 仓库里", file=sys.stderr)
        raise SystemExit(1)
    return Path(r.stdout.strip())


def write_temp(text: str) -> Path:
    f = tempfile.NamedTemporaryFile(
        "w", suffix=".txt", delete=False, encoding="utf-8", newline="\n")
    with f:
        f.write(text)
    return Path(f.name)


def main() -> int:
    ap = argparse.ArgumentParser(description="同步实验状态到 GitHub")
    ap.add_argument("-m", "--message", required=True, help="提交信息（写清改了什么 + 依据哪个数）")
    ap.add_argument("-t", "--tag", default="", help="可选标签，如 arm-n4.5 / eval-h4 / retract-f04")
    ap.add_argument("--dry-run", action="store_true", help="只看会提交什么，不提交不推送")
    a = ap.parse_args()

    root = repo_root()
    print(f"仓库：{root}")

    git("add", "-A")
    staged = [x for x in git("diff", "--cached", "--name-only").stdout.splitlines() if x.strip()]

    # ---- 硬保护：语料不得入库 ----
    bad = [p for p in staged
           if p.startswith(CORPUS_PREFIXES) or any(pat in p for pat in CORPUS_PATTERNS)]
    if bad:
        print("!! 暂存区里出现不该入库的语料，已中止：", file=sys.stderr)
        for p in bad[:20]:
            print(f"   {p}", file=sys.stderr)
        print("   处理：git reset HEAD -- <上面这些路径>；检查 .gitignore 是否被 git add -f 绕过。",
              file=sys.stderr)
        return 1

    if not staged:
        print("没有改动，跳过提交。")
        return 0

    print(f"待提交 {len(staged)} 个文件：")
    for p in staged[:12]:
        print(f"   {p}")
    if len(staged) > 12:
        print(f"   …… 另有 {len(staged) - 12} 个")

    if a.dry_run:
        print("\n--dry-run：未提交、未推送。")
        return 0

    # ---- 提交 ----
    msg = write_temp(a.message)
    try:
        r = git("commit", "-F", str(msg), check=False)
        print(r.stdout.strip() or r.stderr.strip())
        if r.returncode != 0:
            print("!! 提交失败", file=sys.stderr)
            return 1
    finally:
        msg.unlink(missing_ok=True)

    # ---- 可选标签 ----
    if a.tag:
        tmsg = write_temp(a.message)
        try:
            r = git("tag", "-a", a.tag, "-F", str(tmsg), check=False)
            if r.returncode != 0:
                print(f"!! 打标签失败（可能已存在）：{r.stderr.strip()}", file=sys.stderr)
                return 1
            print(f"已打标签：{a.tag}")
        finally:
            tmsg.unlink(missing_ok=True)

    # ---- 推送 ----
    r = git("push", "origin", "HEAD", check=False)
    if r.returncode != 0:
        print(f"!! 推送失败：\n{r.stderr.strip()}", file=sys.stderr)
        err = (r.stderr or "") + (r.stdout or "")
        if any(k in err for k in ("Connection was reset", "Could not connect",
                                  "Failed to connect", "timed out")):
            print("   看起来是 github.com:443 被重置，不是仓库或权限问题。"
                  "改走 SSH（本机已验证可用）：\n"
                  "     git remote set-url origin git@github.com:<user>/<repo>.git\n"
                  "   然后 ssh -T git@github.com 应回 \"Hi <user>!\"。", file=sys.stderr)
        return 1
    if a.tag:
        r = git("push", "origin", a.tag, check=False)
        if r.returncode != 0:
            print(f"!! 标签推送失败：\n{r.stderr.strip()}", file=sys.stderr)
            return 1

    print(f"\n已同步：{len(staged)} 个文件" + (f" · 标签 {a.tag}" if a.tag else ""))
    print(f"远程：{git('remote', 'get-url', 'origin', check=False).stdout.strip()}")
    print("提醒：README §一/§二 与本提交一致吗？不一致请立刻补一次提交。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
