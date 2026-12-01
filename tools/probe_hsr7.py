#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""试出 datav2 数据文件名规则（书籍正文）。"""
import json
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0", "Referer": "https://starrailstation.com/cn/books"}
BASE = "https://starrailstation.com/api/v1/datav2/V4.7Live-17128178-c053/"


def try_get(name):
    url = BASE + name
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            b = r.read(300)
            return r.status, len(b), b[:80]
    except Exception as e:
        return None, 0, str(e)[:40]


def main():
    cands = []
    for pid in ("728119",):
        for pat in ("{}.json", "book/{}.json", "books/{}.json", "book_{}.json",
                    "books_{}.json", "readable/{}.json", "book/{}/1.json", "{}/1.json"):
            cands.append(pat.format(pid))
    cands += ["books.json", "book.json", "index.json", "books/index.json",
              "meta.json", "manifest.json", "strings.json"]
    for c in cands:
        st, n, head = try_get(c)
        print(f"{c:28s} {st} {n} {head}")

    # 在 bundle 里找 book 相关 loader
    js = urllib.request.urlopen(urllib.request.Request(
        "https://starrailstation.com/static/js/index.b924af2a.js", headers=UA), timeout=60
    ).read().decode("utf-8", "ignore")
    hits = [m.start() for m in re.finditer(r'"book"', js)]
    print("\n\"book\" occurrences:", len(hits))
    for i in hits[:6]:
        print("  ...", js[max(0, i - 120): i + 140].replace("\n", " "))


if __name__ == "__main__":
    main()
