# -*- coding: utf-8 -*-
"""预编译检查器：在跑脚本之前用 ast.parse 验证语法。

若失败且出错行含汉字 + ASCII 双引号，明确提示「中文文本请用「」」——
这是本线触发过 5 次的老 bug（ASCII 双引号截断中文字符串）。

用法：python -X utf8 code/qa_lint_quotes.py <file.py> [...]
退出码 1 = 有文件语法不通过。
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

CJK = re.compile(r"[\u4e00-\u9fff]")


def main(paths: list[str]) -> int:
    bad = 0
    for p in paths:
        f = Path(p)
        if not f.exists():
            print("!! 不存在：%s" % p)
            bad += 1
            continue
        src = f.read_text(encoding="utf-8-sig")
        try:
            ast.parse(src)
            print("OK   %s" % f.name)
        except SyntaxError as e:
            bad += 1
            line = (src.splitlines()[e.lineno - 1] if e.lineno and e.lineno <= len(src.splitlines()) else "")
            print("FAIL %s:%s  %s" % (f.name, e.lineno, e.msg))
            print("     %s" % line.strip()[:140])
            if CJK.search(line) and '"' in line:
                print("     ⇒ 该行含汉字与 ASCII 双引号：请把中文里的 \" 换成「」")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
