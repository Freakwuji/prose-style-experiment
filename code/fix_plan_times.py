# -*- coding: utf-8 -*-
"""更正 plans/170-175 里我编写的估计时间戳：统一换成真实 git 提交时间。

背景：这几份文档头部的「2026-12-04 06:35–07:10」等时间区间是我凭批次顺序估的，
与 git 实际提交时间不符（真实为 04:00–04:10 一带）。论文/报告类工件不容这种虚构，
故一律改为「以 git 提交时间为准」并给出实际时间。

用法：python -X utf8 code/fix_plan_times.py [--apply]
"""
import io
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPLY = "--apply" in sys.argv
PAT = re.compile(r"^> 2026-12-04 \d{2}:\d{2}–\d{2}:\d{2}，s31。", re.M)


def commit_time(p: Path) -> str:
    rel = p.relative_to(ROOT).as_posix()
    out = subprocess.run(["git", "log", "-1", "--format=%ci", "--", rel],
                         cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    return (out.stdout or "").strip() or "未知"


def main() -> int:
    for p in sorted(ROOT.glob("plans/17[0-5]-*.md")):
        s = p.read_text(encoding="utf-8")
        if not PAT.search(s):
            print("skip %s（无估计时间行）" % p.name)
            continue
        t = commit_time(p)
        new = PAT.sub("> 时间：%s 提交（以 git 提交时间为准；原写的区间为批次顺序估计值，已更正）。\n> " % t,
                      s, count=1)
        # 去掉替换后可能出现的「\n> 2026-12-04 ...」残句
        new = new.replace("\n> 。", "\n> ")
        print("%s\n   旧：%s\n   新：%s" % (p.name, PAT.search(s).group(0)[:60],
                                          new.splitlines()[2][:100]))
        if APPLY:
            p.write_text(new, encoding="utf-8", newline="")
    print("\n%s" % ("已写入" if APPLY else "预演（加 --apply 写入）"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
