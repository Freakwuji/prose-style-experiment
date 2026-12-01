#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""看 getPreloadedConfig 怎么把 '../datares/books/x.json' 变成真实请求。"""
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0"}


def main():
    js = urllib.request.urlopen(urllib.request.Request(
        "https://starrailstation.com/static/js/index.b924af2a.js", headers=UA), timeout=60
    ).read().decode("utf-8", "ignore")
    for m in re.finditer(r"getPreloadedConfig", js):
        print("ctx:", js[max(0, m.start() - 60): m.start() + 80].replace("\n", " "))

    # 找配置读取函数本体：形如 function XX(e){...datares...}
    for m in re.finditer(r"datares", js):
        print("\ndatares:", js[max(0, m.start() - 200): m.start() + 120].replace("\n", " "))


if __name__ == "__main__":
    main()
