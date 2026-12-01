#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""解析 GLOBAL_ENV（花括号扫描）并列出与 books/pageId 有关的路由。"""
import json
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0"}


def get(u, n=900000):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
        return r.read(n).decode("utf-8", "ignore")


def scan_json(text, start):
    """从 start 处的 '{' 起做花括号配对，返回解析好的 dict。"""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start:i + 1])
    raise ValueError("unbalanced")


def main():
    html = get("https://starrailstation.com/cn/books", 500000)
    i = html.find("window.GLOBAL_ENV=")
    env = scan_json(html, html.find("{", i))
    print("GLOBAL_ENV:", {k: env.get(k) for k in
                          ("ZONE", "API_URL", "DATA_URL", "DEPLOYMENT_ID", "DATA_ENV", "REVISION")})

    js = get("https://starrailstation.com/static/js/index.b924af2a.js", 900000)
    paths = sorted(set(re.findall(r'path:"([^"]{0,60})"', js)))
    print("\nroutes total:", len(paths))
    for p in paths:
        if "pageId" in p or "book" in p:
            print("   ", p)

    dep = str(env.get("DEPLOYMENT_ID") or "")
    for uid in ("728119", "409773"):
        for tmpl in (f"/api/v1/datav2/{dep}/{uid}", f"/api/v1/datav2/{dep}/book/{uid}",
                     f"/api/v1/datav2/{dep}/books/{uid}", f"/api/v1/books/{uid}"):
            try:
                r = urllib.request.urlopen(urllib.request.Request(
                    "https://starrailstation.com" + tmpl, headers=UA), timeout=25)
                print("OK", tmpl, r.status, len(r.read(500)))
            except Exception as e:
                print("--", tmpl, str(e)[:40])


if __name__ == "__main__":
    main()
