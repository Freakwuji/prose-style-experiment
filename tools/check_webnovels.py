#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""检查网文语料的数据卫生：乱码率、站点水印/广告残留、章节切分是否可靠。

只输出计数与命中词，不打印正文。
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "code"))
from metrics import n_chars  # noqa: E402

WATERMARKS = ["笔趣阁", "本章未完", "请收藏", "最新章节", "www.", "http", "手机版", "无弹窗",
              "首发", "更新最快", "加入书签", "百度搜索", "投推荐票", "月票"]
CHAPTER = re.compile(r"^\s*第\s*[0-9零一二三四五六七八九十百千万两]{1,9}\s*[章节回卷]", re.M)


def read_any(p):
    raw = p.read_bytes()
    for enc in ("utf-8", "utf-8-sig", "gb18030", "gbk"):
        try:
            t = raw.decode(enc)
            if t.count("\ufffd") < 50:
                return t.replace("\r\n", "\n"), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "ignore").replace("\r\n", "\n"), "utf-8(ignore)"


def main():
    rows = []
    for p in sorted(ROOT.glob("*.txt")):
        t, enc = read_any(p)
        bad = t.count("\ufffd")
        wm = {w: t.count(w) for w in WATERMARKS if t.count(w) > 0}
        ch = CHAPTER.findall(t)
        rows.append({
            "file": p.name, "encoding": enc, "chars": n_chars(t),
            "replacement_chars": bad, "bad_rate_per10k": round(10000.0 * bad / max(len(t), 1), 2),
            "chapter_headings": len(ch), "watermarks": wm,
        })
        print(f"{p.name:24s} {enc:12s} {n_chars(t):>9d}字 乱码{bad:>6d} "
              f"({rows[-1]['bad_rate_per10k']:.2f}/万) 章{len(ch):>5d} 水印{len(wm)}种 {list(wm)[:4]}")
    dest = ROOT / "results" / "corpus_webnovels_quality.json"
    dest.write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("写入", dest)


if __name__ == "__main__":
    main()
