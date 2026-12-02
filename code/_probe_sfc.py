# -*- coding: utf-8 -*-
"""列出 VeejaLiu/ScienceFictionCollection 顶层作者目录（只读探针，输出很短）。"""
from __future__ import annotations

import json
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO = "VeejaLiu/ScienceFictionCollection"
URL = f"https://api.github.com/repos/{REPO}/contents/"

req = urllib.request.Request(URL, headers={"User-Agent": "dsh-probe", "Accept": "application/vnd.github+json"})
with urllib.request.urlopen(req, timeout=30) as r:
    data = json.load(r)

dirs = [d for d in data if d["type"] == "dir"]
print(f"顶层目录 {len(dirs)} 个：")
for d in dirs:
    print("  ", d["path"])
