"""统计仓库里"用 errors=replace 读文件"的规模（`plans/365`）。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent

BAD = ('errors="replace"', "errors='replace'")


def main() -> int:
    files = lines = 0
    hit = []
    for p in sorted((ROOT / "code").glob("*.py")):
        n = 0
        for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if not any(b in ln for b in BAD):
                continue
            if "stdout" in ln or "stderr" in ln:
                continue
            n += 1
        if n:
            files += 1
            lines += n
            hit.append((n, p.name))
    hit.sort(reverse=True)
    print("含「用 replace 读文件」的脚本数：%d，总行数：%d" % (files, lines))
    for n, f in hit[:12]:
        print("  %-30s %d" % (f, n))

    # 语料编码分布
    c = {"utf8": 0, "gbkish": 0}
    gbk = []
    for p in (ROOT / "作品").rglob("*.txt"):
        raw = p.read_bytes()
        try:
            raw.decode("utf-8-sig")
            c["utf8"] += 1
        except UnicodeDecodeError:
            c["gbkish"] += 1
            gbk.append(p)
    print("\n作品 txt：%s" % c)
    from collections import Counter
    tops = Counter(p.relative_to(ROOT / "作品").parts[0] for p in gbk)
    print("非 UTF-8 归属：%s" % dict(tops))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
