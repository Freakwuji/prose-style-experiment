#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""探查 StarRailRes 仓库里中文可读书籍文本的目录结构（逐层列目录，不整树下）。"""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0"}


def api(path):
    url = "https://api.github.com/repos/Mar-7th/StarRailRes/contents/" + path
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=45) as r:
        return json.loads(r.read())


def show(path):
    try:
        items = api(path)
    except Exception as e:
        print(f"[{path}] FAIL {str(e)[:110]}")
        return []
    names = [(i["type"], i["name"], i.get("size", 0)) for i in items]
    print(f"[{path}] {len(names)} entries")
    for t, n, s in names[:25]:
        print(f"   {t:4s} {n}  {s}")
    return names


def main():
    for p in ("index_new/cn",):
        show(p)
    show("index_new/cn/readable")


if __name__ == "__main__":
    main()
