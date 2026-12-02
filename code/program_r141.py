# -*- coding: utf-8 -*-
"""R141（零 API）：低分层真人窗口是否 OCR 损坏？—— 非法字符比例与拉丁/数字混杂度。"""
from __future__ import annotations

import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import program_r53 as P  # noqa: E402
from program_r83 import LIU  # noqa: E402

OK = set("。，、！？：；「」『』“”‘’（）()—…《》〈〉·　 \n\r\t")


def cjk(c: str) -> bool:
    return "\u4e00" <= c <= "\u9fff"


def profile(t: str) -> dict:
    n = max(len(t), 1)
    bad = sum(1 for c in t if not (cjk(c) or c in OK))
    latin = sum(1 for c in t if c.isascii() and c.isalpha())
    digits = sum(1 for c in t if c.isdigit())
    punct = t.count("，") + t.count("。")
    return {"非法%": bad / n * 100, "拉丁%": latin / n * 100, "数字%": digits / n * 100,
            "每百字标点": punct / n * 100}


def main():
    raw = LIU.read_text(encoding="utf-8", errors="ignore")
    doc = P.load()
    rows = []
    for i in range(14):
        v = P.get(doc, "R126", f"real_刘|{i}")
        s = v.get("score") if isinstance(v, dict) else None
        if s is None:
            continue
        rows.append((i, s, profile(raw[i * 5000:i * 5000 + 900])))
    low = [r for r in rows if r[1] <= 40]
    high = [r for r in rows if r[1] >= 78]
    print(f"  {'段':<4}{'分':>4}{'非法%':>8}{'拉丁%':>8}{'数字%':>8}{'每百字标点':>10}")
    for i, s, f in rows:
        print(f"  #{i:<3}{s:>4}{f['非法%']:>8.2f}{f['拉丁%']:>8.2f}{f['数字%']:>8.2f}{f['每百字标点']:>10.1f}")
    for name, grp in (("低分层", low), ("高分层", high)):
        if grp:
            print(f"  {name} n={len(grp)} 均值："
                  + "  ".join(f"{k}={st.mean(f[k] for _, _, f in grp):.2f}" for k in ("非法%", "拉丁%", "数字%", "每百字标点")))
    if low and high:
        print("\n  差值（低−高）："
              + "  ".join(f"{k}={st.mean(f[k] for _, _, f in low) - st.mean(f[k] for _, _, f in high):+.2f}"
                         for k in ("非法%", "拉丁%", "数字%", "每百字标点")))


if __name__ == "__main__":
    main()
