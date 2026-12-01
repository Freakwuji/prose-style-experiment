#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""探查 thebowja/starrail-data（含可读书籍文本）与 Genshin 文本镜像的可得性。"""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0"}


def contents(repo, path=""):
    url = f"https://api.github.com/repos/{repo}/contents/{path}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=45) as r:
        return json.loads(r.read())


def show(repo, path=""):
    try:
        items = contents(repo, path)
    except Exception as e:
        print(f"[{repo}/{path}] FAIL {str(e)[:110]}")
        return []
    if isinstance(items, dict):
        print(f"[{repo}/{path}] single file {items.get('size')}")
        return []
    print(f"[{repo}/{path}] {len(items)} entries")
    for i in items:
        print(f"   {i['type']:4s} {i['name']}  {i.get('size', 0)}")
    return items


def main():
    show("thebowja/starrail-data")
    show("thebowja/starrail-data", "data")
    show("thebowja/starrail-data", "data/cn")


if __name__ == "__main__":
    main()
