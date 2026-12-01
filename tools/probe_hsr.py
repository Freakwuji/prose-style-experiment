#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""探查 starrailstation.com 数据接口：抓全部 app bundle，提取 /api 路径与 datav2 上下文。"""
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Accept": "*/*"}


def get(url, limit=600000):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=45) as r:
        return r.read(limit).decode("utf-8", "ignore")


def main():
    html = get("https://starrailstation.com/cn/books", 300000)
    srcs = re.findall(r'<script[^>]*src="([^"]+)"', html)
    app = [s for s in srcs if s.startswith("/static/js/")]
    print("app bundles:", app)
    paths, hosts, ctx = set(), set(), []
    for s in app:
        js = get("https://starrailstation.com" + s)
        paths |= set(re.findall(r'["\'`](/api/[A-Za-z0-9/_.{}$-]+)["\'`]', js))
        paths |= set(re.findall(r'["\'`](/api/v1/[A-Za-z0-9/_.{}$-]+)', js))
        hosts |= set(re.findall(r'https://[a-z0-9.-]*(?:starrail|hsr)[a-z0-9.-]*', js))
        for m in re.finditer(r"datav2", js):
            ctx.append(js[max(0, m.start() - 90): m.start() + 90].replace("\n", " "))
    print("\napi paths:")
    for p in sorted(paths):
        print("   ", p)
    print("\nhosts:", sorted(hosts)[:8])
    print("\ndatav2 contexts:", len(ctx))
    for c in ctx[:6]:
        print("   ...", c)


if __name__ == "__main__":
    main()
