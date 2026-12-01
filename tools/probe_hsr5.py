#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""在 JS bundle 里找书籍正文的接口模板（DATA_URL 用法）。"""
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0"}


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode(
        "utf-8", "ignore")


def main():
    html = get("https://starrailstation.com/cn/books")
    srcs = [s for s in re.findall(r'<script[^>]*src="([^"]+)"', html) if s.startswith("/static/js/")]
    # 页面里还有 webpack 动态 chunk 清单，先看它们
    chunks = sorted(set(re.findall(r'/static/js/[0-9]+\.[a-f0-9]+\.js', html)))
    print("chunks in html:", len(chunks), chunks[:8])
    targets = srcs + chunks
    for s in targets:
        try:
            js = get("https://starrailstation.com" + s)
        except Exception as e:
            print("skip", s, str(e)[:60])
            continue
        marks = []
        for pat in (r"DATA_URL", r"pageId", r"books/", r"datav2/"):
            if pat in js:
                marks.append(pat)
        if not marks:
            continue
        print(f"\n== {s}  size={len(js)}  marks={marks}")
        for m in re.finditer(r"DATA_URL", js):
            print("   ctx:", js[max(0, m.start() - 120): m.start() + 160].replace("\n", " "))
        for m in list(re.finditer(r"pageId", js))[:3]:
            print("   pid:", js[max(0, m.start() - 100): m.start() + 100].replace("\n", " "))


if __name__ == "__main__":
    main()
