#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""确定书籍 JSON 的实际基址（页面里是 '../datares/books/<id>.json'）。"""
import urllib.request

UA = {"User-Agent": "Mozilla/5.0", "Referer": "https://starrailstation.com/cn/book/728119"}
BASES = [
    "https://starrailstation.com/cn/datares/books/728119.json",
    "https://starrailstation.com/datares/zh_CN/books/728119.json",
    "https://starrailstation.com/datares/cn/books/728119.json",
    "https://starrailstation.com/gamedata/cn/datares/books/728119.json",
    "https://starrailstation.com/cn/datares/books/728119",
    "https://cdn.starrailstation.com/datares/zh_CN/books/728119.json",
    "https://cdn.starrailstation.com/datares/cn/books/728119.json",
    "https://starrailstation.com/datares/books/728119/0.json",
]


def main():
    for u in BASES:
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20) as r:
                b = r.read(300).decode("utf-8", "ignore")
            print("OK ", u, len(b), b[:120].replace("\n", " "))
        except Exception as e:
            print("-- ", u, str(e)[:45])


if __name__ == "__main__":
    main()
