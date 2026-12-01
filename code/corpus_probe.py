# -*- coding: utf-8 -*-
"""探明刘慈欣全合集的正文分隔形式，供后续按篇切分使用。只读。"""
import re
import sys
from pathlib import Path

SRC = Path(r"D:\My World\Fictions\刘慈欣小说全合集-50篇短中长.txt")


def main() -> int:
    text = SRC.read_text(encoding="utf-8-sig", errors="replace")
    lines = text.splitlines()
    print(f"total_lines={len(lines)} chars={len(text)}")

    # 1) 目录区：前 80 行里的编号标题
    toc = []
    for i, ln in enumerate(lines[:80]):
        m = re.match(r"^\s*(\d{1,2})\s*《(.+?)》\s*(.*)$", ln)
        if m:
            toc.append((i + 1, int(m.group(1)), m.group(2), m.group(3).strip()))
    print(f"toc_hits={len(toc)} first={toc[0][:3] if toc else None} last={toc[-1][:3] if toc else None}")

    # 2) 正文里的候选分隔行：整行基本就是《标题》
    cands = []
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not s or len(s) > 40:
            continue
        m = re.match(r"^《(.+?)》$", s)
        if m:
            cands.append((i + 1, m.group(1)))
        else:
            m2 = re.match(r"^(?:第[零一二三四五六七八九十百]+[章節节])?\s*(\d{1,2})?\s*《(.+?)》$", s)
            if m2:
                cands.append((i + 1, m2.group(2)))
    print(f"standalone_title_lines={len(cands)}")
    for ln, t in cands[:80]:
        print(f"  L{ln}: {t}")

    # 3) 每个目录标题在正文中的出现次数与首次位置（跳过目录区）
    print("\n--- per-title occurrences after TOC ---")
    for ln, num, title, rest in toc:
        pat = re.compile(re.escape(title))
        hits = [i + 1 for i, l in enumerate(lines) if pat.search(l)]
        body = [h for h in hits if h > 60]
        first = body[0] if body else None
        first_line = lines[first - 1].strip()[:40] if first else ""
        print(f"{num:>2} {title[:16]:<18} hits={len(hits):>3} body_first=L{first} :: {first_line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
