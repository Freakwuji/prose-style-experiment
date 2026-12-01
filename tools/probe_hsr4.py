#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""定位 starrailstation 书籍正文的取数方式（页面内 JSON / 接口 / 路由）。"""
import json
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0"}
HTML = urllib.request.urlopen(
    urllib.request.Request("https://starrailstation.com/cn/books", headers=UA), timeout=45
).read().decode("utf-8", "ignore")

print("len", len(HTML))
for m in re.finditer(r"datav2", HTML):
    print("ctx:", HTML[max(0, m.start() - 150): m.start() + 110].replace("\n", " "))

# 内联 JSON：找 `{...}` 里带 pageId 的 blob
i = HTML.find('"pageId"')
if i > 0:
    start = HTML.rfind("[", 0, i)
    print("\nblob start offset", start)
    seg = HTML[start:start + 300]
    print("blob head:", seg[:300])

# 路由线索
for pat in (r'"/cn/[a-z-]+"', r"pageId", r"worldId", r"volumeCount"):
    print(pat, "count", len(re.findall(pat, HTML)))

# 页面里的 a 标签样例
anchors = re.findall(r"<a [^>]{0,200}>", HTML)[:6]
print("\nanchors:", anchors)
print("\nscript ids:", re.findall(r'<script[^>]*id="([^"]+)"', HTML)[:10])
print("has 目录 marker:", "tableOfContents" in HTML, "| has volume:", '"volume"' in HTML)
