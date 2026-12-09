# -*- coding: utf-8 -*-
"""行尾卫生闸（第 21 道）：抓住 **裸 CR**（\\r 不跟 \\n）与 **CR 串**（\\r\\r）。

为什么加这道闸（2026-12-10 一天之内被同一类 bug 咬两次）：
  ① `code/qq_preprint_pack.py` 的源文件本身混了裸 CR，发出去的 `README_复现.md` 带 CR-only 换行，
     在 Linux/GitHub 上会压成一行；
  ② 我自己写的补丁脚本 `s.replace("\\n", nl)` + `io.open(..., "w", newline=nl)` **翻译了两遍**，
     每写一遍每行多一个裸 CR；`main.md` 被写三遍 ⇒ 3391 个裸 CR，S6 贡献列表的 `\\n\\n` 正则
     当场失效（症状像"内容坏了"，其实是行尾坏了，排查代价远大于 bug 本身）。

规则：B 线自有面（`code/qq_*.py`、`paper/B线/`、`preprint/`、`PROJECT.md`）**必须零裸 CR**；
其余被 git 跟踪的文本文件（A 线与 `docs/`、`plans/` 里的他人文件）只**报告不判失败**——
这道闸管的是自己写坏的东西，不是别人的历史行尾。CRLF 结尾是允许的（Windows 侧一直是 CRLF）。

用法：python -X utf8 code/qq_eol_hygiene.py [--all]   # --all 连警告明细一起打
退出码 0 = B 线自有面干净。
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MINE = ("code/qq_", "paper/B线/", "preprint/", "PROJECT.md")     # 判失败
OTHERS = ("docs/", "plans/", "paper/", "code/")                   # 只报告
SKIP_EXT = {".png", ".jpg", ".pdf", ".zip", ".npy", ".pkl", ".docx", ".xlsx", ".pptx"}


def tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True)
    if out.returncode != 0:
        raise SystemExit("git ls-files 失败：%s" % out.stderr.decode("utf-8", "replace")[:200])
    return [p.decode("utf-8") for p in out.stdout.split(b"\0") if p]


def scan(rel: str) -> tuple[int, int]:
    b = (ROOT / rel).read_bytes()
    bare = b.count(b"\r") - b.count(b"\r\n")          # 裸 CR：CR 后面不是 LF
    runs = b.count(b"\r\r")                            # CR 串：翻译两遍的指纹
    return bare, runs


def main() -> int:
    args = sys.argv[1:]
    bad, warn, n_txt = [], [], 0
    for rel in tracked():
        if Path(rel).suffix.lower() in SKIP_EXT:
            continue
        try:
            bare, runs = scan(rel)
        except (OSError, UnicodeDecodeError):
            continue
        n_txt += 1
        if not (bare or runs):
            continue
        (bad if rel.startswith(MINE) else warn).append((rel, bare, runs))
    for rel, bare, runs in sorted(bad):
        print("❌ %s　裸CR %d　CR串 %d" % (rel, bare, runs))
    if warn:
        print("ℹ️ 非 B 线自有面有 %d 个文件行尾不干净（只报告，不判失败）：%s"
              % (len(warn), "、".join(w[0] for w in sorted(warn)[:6]) + ("…" if len(warn) > 6 else "")))
        if "--all" in args:
            for rel, bare, runs in sorted(warn):
                print("   · %-52s 裸CR %d CR串 %d" % (rel[:52], bare, runs))
    print("扫描 %d 个被跟踪文本文件：B 线自有面违例 %d" % (n_txt, len(bad)))
    if bad:
        print("修法：读全文 → 把 `\\r+\\n` 收成一个换行 → 按 HEAD 的原行尾**一次性**写回"
              "（open 的 newline 参数给空串，别再让 io 翻译第二遍）。")
        return 1
    print("✅ 行尾卫生通过：B 线自有面无裸 CR / 无 CR 串。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
