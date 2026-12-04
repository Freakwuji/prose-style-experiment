# -*- coding: utf-8 -*-
"""R373：修引号未闭合——只许新增 `”`，不许动别的字符。

用法：
  python -X utf8 code/quote_fix.py --src pg --dst pg2
  python -X utf8 code/quote_fix.py --audit            # 只审计全部臂的未配率
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TERM = "。！？…"


def fix(text: str) -> tuple[str, int, int]:
    """返回 (新文本, 修复段数, 多漏未修段数)。"""
    paras = text.split("\n")
    fixed = extra = 0
    for i, p in enumerate(paras):
        s = p.strip()
        if not s:
            continue
        d = s.count("“") - s.count("”")
        if d <= 0:
            continue
        if s[-1] in TERM:
            paras[i] = p.rstrip() + "”"
            fixed += 1
            if d > 1:
                extra += 1
        else:
            extra += 1
    return "\n".join(paras), fixed, extra


def audit() -> None:
    base = ROOT / "results" / "gen_v9"
    print("%-10s %6s %6s %8s" % ("臂", "“", "”", "未配率"))
    rows = []
    for d in sorted(p for p in base.iterdir() if p.is_dir()):
        fs = sorted(d.glob("sc*.md"))
        if not fs:
            continue
        o = c = 0
        for f in fs:
            t = f.read_text(encoding="utf-8")
            o += t.count("“")
            c += t.count("”")
        if o:
            rows.append((d.name, o, c, (o - c) / o * 100))
    for name, o, c, r in sorted(rows, key=lambda z: z[3]):
        print("%-10s %6d %6d %7.1f%%" % (name, o, c, r))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="pg")
    ap.add_argument("--dst", default="pg2")
    ap.add_argument("--audit", action="store_true")
    a = ap.parse_args()
    if a.audit:
        audit()
        return 0
    src = ROOT / "results" / "gen_v9" / a.src
    dst = ROOT / "results" / "gen_v9" / a.dst
    dst.mkdir(parents=True, exist_ok=True)
    if (src / "entities.json").exists():
        (dst / "entities.json").write_bytes((src / "entities.json").read_bytes())
    for f in sorted(src.glob("sc*.md")):
        t = f.read_text(encoding="utf-8")
        out, nfix, extra = fix(t)
        same = "".join(ch for ch in t if ch != "”") == "".join(ch for ch in out if ch != "”")
        (dst / f.name).write_text(out, encoding="utf-8", newline="")
        o, c = out.count("“"), out.count("”")
        print("%-5s 修 %d 段 多漏 %d  “%d ”%d 其他字符全同=%s" % (f.stem, nfix, extra, o, c, same))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
